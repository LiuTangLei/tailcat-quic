// Copyright (c) Tailscale Inc & contributors
// SPDX-License-Identifier: BSD-3-Clause

//go:build !js

package tailcat

import (
	"fmt"
	"net/netip"
	"slices"
	"sync"
	"testing"
	"time"

	"tailscale.com/disco"
	"tailscale.com/tailcfg"
	"tailscale.com/types/key"
	"tailscale.com/types/netmap"
	"tailscale.com/wgengine"
)

func endpointPeers(n int) (*locoBackend, []*tailcfg.Node, key.DiscoPrivate) {
	lb := newLocoBackend(key.NewNode(), PresharedKey{})
	lb.clients = make(map[key.NodePublic]*tailcfg.Node)
	lb.nm = &netmap.NetworkMap{}
	lb.eps = []netip.AddrPort{netip.MustParseAddrPort("192.0.2.1:1234")}
	var peers []*tailcfg.Node
	dk := key.NewDisco()
	for range n {
		node := &tailcfg.Node{Key: key.NewNode().Public(), DiscoKey: dk.Public()}
		lb.clients[node.Key] = node
		lb.nm.Peers = append(lb.nm.Peers, node.View())
		peers = append(peers, node)
	}
	return lb, peers, dk
}

func TestEndpointAdmissionTargetsOnlyNewClient(t *testing.T) {
	for _, n := range []int{1, 32, 256} {
		t.Run(fmt.Sprint(n), func(t *testing.T) {
			lb, peers, _ := endpointPeers(n)
			client := peers[n-1]
			var sent []key.NodePublic
			lb.sendEndpointPacket = func(k key.NodePublic, _ []byte) { sent = append(sent, k) }
			lb.advertiseEndpoints(client)
			delete(lb.clients, client.Key)
			lb.advertiseEndpoints(client)
			lb.clients[client.Key] = &tailcfg.Node{Key: client.Key, DiscoKey: client.DiscoKey}
			lb.advertiseEndpoints(client) // stale admission after removal and rejoin
			if !slices.Equal(sent, []key.NodePublic{client.Key}) {
				t.Fatalf("sent to %v, want only the admitted client once", sent)
			}
		})
	}
}

func TestEndpointBroadcastCoalescesChanges(t *testing.T) {
	lb, peers, dk := endpointPeers(2)
	started, release := make(chan struct{}), make(chan struct{})
	unblock := sync.OnceFunc(func() { close(release) })
	defer unblock()
	type message struct {
		key    key.NodePublic
		packet []byte
	}
	sends := make(chan message, 8)
	lb.sendEndpointPacket = func(k key.NodePublic, packet []byte) {
		select {
		case <-started:
		default:
			close(started)
			<-release
		}
		sends <- message{k, packet}
	}
	change := func(port uint16) netip.AddrPort {
		ep := netip.AddrPortFrom(netip.MustParseAddr("192.0.2.1"), port)
		lb.onEngineStatus(&wgengine.Status{LocalAddrs: []tailcfg.Endpoint{{Addr: ep}, {Addr: ep}}}, nil)
		return ep
	}
	initial := change(1001)
	select {
	case <-started:
	case <-time.After(3 * time.Second):
		t.Fatal("initial broadcast did not start")
	}
	change(1002)
	change(1003)
	last := change(1004)
	unblock()
	decrypt := dk.Shared(lb.discoPublic())
	for _, ep := range []netip.AddrPort{initial, last} {
		for _, node := range peers {
			select {
			case send := <-sends:
				body, ok := decrypt.Open(send.packet[len(disco.Magic)+key.DiscoPublicRawLen:])
				if !ok || send.key != node.Key {
					t.Fatal("wrong peer or malformed discovery packet")
				}
				msg, err := disco.Parse(body)
				if err != nil {
					t.Fatal(err)
				}
				if got := msg.(*disco.CallMeMaybe).MyNumber; !slices.Equal(got, []netip.AddrPort{ep}) {
					t.Fatalf("endpoints = %v, want %v", got, ep)
				}
			case <-time.After(3 * time.Second):
				t.Fatal("broadcast stalled")
			}
		}
	}
	lb.endpointMu.Lock()
	defer lb.endpointMu.Unlock()
	change(1004) // identical endpoint sets do not requeue
	lb.mu.Lock()
	defer lb.mu.Unlock()
	if lb.broadcastQueued || len(sends) != 0 {
		t.Fatal("redundant broadcast")
	}
}

func BenchmarkEndpointAdvertisements(b *testing.B) {
	for _, n := range []int{1, 32, 256} {
		lb, peers, _ := endpointPeers(n)
		for _, mode := range []string{"broadcast", "admission"} {
			b.Run(fmt.Sprintf("%s/%d", mode, n), func(b *testing.B) {
				var target *tailcfg.Node
				if mode == "admission" {
					target = peers[n-1]
				}
				count := 0
				lb.sendEndpointPacket = func(key.NodePublic, []byte) { count++ }
				for b.Loop() {
					lb.advertiseEndpoints(target)
				}
				b.ReportMetric(float64(count)/float64(b.N), "packets/op")
			})
		}
	}
}
