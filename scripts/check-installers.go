// Copyright (c) Tailcat-QUIC contributors
// SPDX-License-Identifier: BSD-3-Clause

//go:build ignore

// Run with go run -mod=readonly scripts/check-installers.go -version vX.Y.Z.
// Check the actual Git objects, not the checkout's potentially newer installers.
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strings"

	"golang.org/x/mod/module"
	"golang.org/x/mod/sumdb/dirhash"
	"golang.org/x/mod/zip"
)

const app = "github.com/LiuTangLei/tailcat-quic"

func git(args ...string) string {
	cmd := exec.Command("git", args...)
	cmd.Stderr = os.Stderr
	data, err := cmd.Output()
	if err != nil {
		log.Fatal(err)
	}
	return strings.TrimSpace(string(data))
}

// Read the fork directly because the local plain tag may refer to upstream.
func publishedCommit(tag string) string {
	ref := "refs/tags/" + tag
	refs := git("ls-remote", "https://"+app+".git", ref, ref+"^{}")
	var id string
	for line := range strings.SplitSeq(refs, "\n") {
		hash, name, _ := strings.Cut(line, "\t")
		if name == ref+"^{}" {
			return hash
		}
		if name == ref {
			id = hash
		}
	}
	if id == "" {
		log.Fatal("missing published tag ", tag)
	}
	return id
}

func commit(ref string) string {
	return git("rev-parse", "--verify", "--end-of-options", ref+"^{commit}")
}

// The nested install/go.mod excludes install/ from the application module.
// Updating its pinned digest therefore leaves the application digest unchanged.
func sourceSum(tag, revision string) (string, error) {
	f, err := os.CreateTemp("", "tailcat-source-*.zip")
	if err != nil {
		return "", err
	}
	defer os.Remove(f.Name())
	// x/mod detects Git by the .git directory in the main checkout.
	// Linked checkouts share that object database. Always archive the
	// resolved commit, independent of the main checkout's HEAD and files.
	root := filepath.Dir(git("rev-parse", "--path-format=absolute", "--git-common-dir"))
	err = zip.CreateFromVCS(f, module.Version{Path: app, Version: tag}, root, revision, "")
	closeErr := f.Close()
	if err != nil {
		return "", err
	}
	if closeErr != nil {
		return "", closeErr
	}
	return dirhash.HashZip(f.Name(), dirhash.Hash1)
}

func require(revision, file, pattern, want string) {
	source := git("show", revision+":"+file)
	values := regexp.MustCompile("(?m)"+pattern).FindAllStringSubmatch(source, -1)
	if len(values) != 1 || values[0][1] != want {
		log.Fatalf("%s at %s: expected exactly one %q matching %s", file, revision, want, pattern)
	}
}

func checkBootstrap(revision, tag, sum string) {
	require(revision, "install/main.go", `^const version = "([^"]+)"$`, tag)
	require(revision, "install/main.go", `^const sourceSum = "([^"]+)"$`, sum)
}

func check(revision, tag, sum string) {
	require(revision, "install.sh", `^[ \t]*version=\$\{TAILCAT_VERSION:-([^}]+)\}$`, tag)
	require(revision, "install.ps1", `^[ \t]*\[string\]\$Version = '([^']+)',$`, tag)
	checkBootstrap(revision, tag, sum)
}

func main() {
	log.SetFlags(0)
	tag := flag.String("version", "", "application release tag")
	revision := flag.String("revision", "HEAD", "application source commit")
	sumOnly := flag.Bool("print-sum", false, "print the application h1 to pin in install/main.go")
	published := flag.Bool("published", false, "also verify the application tag and public module checksum")
	stable := flag.String("stable", "", "also check stable branch and nested installer tag")
	flag.Parse()
	if *sumOnly && (*published || *stable != "") {
		log.Fatal("-print-sum cannot be combined with verification")
	}
	if flag.NArg() != 0 || !regexp.MustCompile(`^v[0-9]+\.[0-9]+\.[0-9]+$`).MatchString(*tag) {
		log.Fatal("expected -version vX.Y.Z")
	}
	rev := commit(*revision)
	sum, err := sourceSum(*tag, rev)
	if err != nil {
		log.Fatal(err)
	}
	if *sumOnly {
		fmt.Println(sum)
		return
	}
	check(rev, *tag, sum)
	if *published || *stable != "" {
		if publishedCommit(*tag) != rev {
			log.Fatal("application tag does not match release commit")
		}
		cmd := exec.Command("go", "mod", "download", "-json", app+"@"+*tag)
		cmd.Dir = os.TempDir() // do not modify the application go.sum
		cmd.Env = append(os.Environ(), "GOWORK=off")
		cmd.Stderr = os.Stderr
		data, err := cmd.Output()
		if err != nil {
			log.Fatal(err)
		}
		var m struct{ Path, Version, Sum string }
		if err := json.Unmarshal(data, &m); err != nil {
			log.Fatal(err)
		}
		if m.Path != app || m.Version != *tag || m.Sum != sum {
			log.Fatal("public module does not match pinned source")
		}
	}
	if *stable != "" {
		check(commit(*stable), *tag, sum)
		checkBootstrap(publishedCommit("install/"+*tag), *tag, sum)
	}
	fmt.Println("Verified installers", *tag, rev, sum)
}
