#!/usr/bin/env python3
"""Finite local builds and release archives; never invokes GitHub Actions.

Test builds may override dependencies. Release packaging requires a clean Git
checkout and immutable public module pins. Upload/publication is not automatic.
"""
from __future__ import annotations
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import zipfile

TARGETS = ('linux/amd64', 'linux/arm64', 'linux/arm', 'darwin/amd64',
           'darwin/arm64', 'windows/amd64', 'windows/arm64')

def capture(*cmd: str) -> str:
    return subprocess.check_output(cmd, text=True).strip()

def check_release_version(version: str, merged_tags: list[str]) -> None:
    # Upstream releases have plain tags. Ignore fork, installer and preview
    # tags and compare numerically (v0.10.0 follows v0.9.0).
    bases = [t for t in merged_tags if re.fullmatch(r'v[0-9]+\.[0-9]+\.[0-9]+', t)]
    if not bases:
        raise ValueError('no merged upstream release tag found, fetch upstream tags first')
    base = max(bases, key=lambda tag: tuple(map(int, tag[1:].split('.'))))
    if not re.fullmatch(re.escape(base) + r'-quic(?:\.[1-9][0-9]*)?', version):
        raise ValueError(f'latest merged upstream release is {base}, use {base}-quic or {base}-quic.N')


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--version', required=True)
    p.add_argument('--platforms', default=','.join(TARGETS))
    p.add_argument('--test-only', action='store_true')
    p.add_argument('--tailscale-root', type=Path)
    p.add_argument('--quic-root', type=Path)
    p.add_argument('--udp-probe', action='store_true')
    p.add_argument('--linux-packages', action='store_true', help='also build .deb/.rpm locally with pinned nFPM')
    a = p.parse_args()
    if not re.fullmatch(r'v\d+\.\d+\.\d+(?:-quic(?:\.\d+)?)?', a.version):
        p.error('use a release version such as v0.8.0-quic')
    os.environ['GOWORK'] = 'off'
    root, out = Path.cwd().resolve(), a.output.resolve()
    if out == root or root in out.parents:
        p.error('output must be outside the checkout')
    targets = a.platforms.split(',')
    if not targets or any(x not in TARGETS for x in targets):
        p.error('unsupported platform')
    if not a.test_only and any(x.startswith('darwin/') for x in targets) and not shutil.which('codesign'):
        p.error('Darwin release archives require codesign; build those targets on macOS')
    dirty = bool(capture('git', 'status', '--porcelain'))
    overrides = [('tailscale.com', a.tailscale_root), ('github.com/quic-go/quic-go', a.quic_root)]
    if not a.test_only and (dirty or any(path for _, path in overrides)):
        p.error('release requires clean source and no local dependency overrides')
    validation = 'docs/release-validation-'+a.version+'.md'
    if not a.test_only:
        try:
            check_release_version(a.version, capture('git', 'tag', '--merged', 'HEAD', '--list', 'v*').splitlines())
        except ValueError as err:
            p.error(str(err))
        if not (root/validation).is_file():
            p.error('missing required release validation document: '+validation)
        subprocess.run(['go', 'run', '-mod=readonly', 'scripts/check-installers.go',
                        '-version', a.version, '-revision', 'HEAD'], check=True)
    if (out / 'build.json').exists():
        p.error('output already contains a build; preserve previous evidence')
    out.mkdir(parents=True, exist_ok=True)
    module_args = []
    if a.test_only:
        mod = out / 'candidate.mod'
        shutil.copyfile(root/'go.mod', mod)
        shutil.copyfile(root/'go.sum', out/'candidate.sum')
        module_args = ['-modfile='+str(mod)]
        for name, path in overrides:
            if path:
                path = path.resolve()
                if not (path/'go.mod').is_file():
                    p.error('missing dependency module')
                subprocess.run(['go', 'mod', 'edit', *module_args, '-replace='+name+'='+str(path)], check=True)
    modules = {}
    for name in ('tailscale.com', 'github.com/quic-go/quic-go', 'github.com/refraction-networking/utls', 'github.com/LiuTangLei/wireguard-go'):
        module = json.loads(capture('go', 'list', '-mod=readonly', *module_args, '-m', '-json', name))
        selected = module.get('Replace') or module
        if not a.test_only and (not selected.get('Version') or not selected.get('Sum')):
            p.error('dependency needs a public immutable version and checksum: '+name)
        modules[name] = {k: selected[k] for k in ('Path', 'Version', 'Sum') if k in selected}
    revision = capture('git', 'rev-parse', 'HEAD')
    record = {'source': revision, 'source_dirty': dirty, 'version': a.version,
              'test_only': a.test_only, 'toolchain': capture('go', 'version'),
              'modules': modules, 'files': {}, 'archives': {}}
    tags = (root/'build-tags.txt').read_text().strip()
    for target in targets:
        goos, arch = target.split('/')
        env = {**os.environ, 'GOOS': goos, 'GOARCH': arch, 'GOARM': '7',
               'CGO_ENABLED': '0', 'GOWORK': 'off'}
        suffix = '.exe' if goos == 'windows' else ''
        binary = out/('tailcat-'+goos+'-'+arch+suffix)
        cmd = ['go','build','-mod=readonly',*module_args,'-buildvcs=true','-trimpath',
               '-tags='+tags,'-ldflags=-s -w -X main.version='+a.version,'-o',str(binary),'./cmd/tailcat']
        subprocess.run(cmd, env=env, check=True)
        if goos == 'darwin' and not a.test_only:
            subprocess.run(['codesign', '--force', '--sign', '-', str(binary)], check=True)
            subprocess.run(['codesign', '--verify', '--strict', str(binary)], check=True)
        record['files'][binary.name] = hashlib.sha256(binary.read_bytes()).hexdigest()
        print('BUILT', target, record['files'][binary.name], flush=True)
        if a.udp_probe and target == 'linux/amd64':
            probe = out/'wancheck-linux-amd64'
            subprocess.run(cmd[:-2]+[str(probe), './internal/wancheck'], env=env, check=True)
            record['files'][probe.name] = hashlib.sha256(probe.read_bytes()).hexdigest()
        if a.test_only:
            continue
        docs = ['LICENSE', 'README.md', 'README.zh-CN.md', 'README.ja.md', 'INSTALL.md', 'SECURITY.md', 'THIRD_PARTY_NOTICES.md']
        docs += ['CHANGELOG.md', 'RELEASING.md', 'docs/manual-release.md',
                 'docs/experimental.md', 'docs/wg-quic4-acceptance-20260927.md']
        docs.append(validation)
        members = [('tailcat'+suffix, binary.read_bytes(), 0o755)]
        members += [(name, (root/name).read_bytes(), 0o644) for name in docs]
        name = 'tailcat_'+a.version[1:]+'_'+goos+'_'+arch+('v7' if arch == 'arm' else '')
        archive = out/(name+('.zip' if goos == 'windows' else '.tar.gz'))
        if goos == 'windows':
            with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as z:
                for filename, data, mode in members:
                    info = zipfile.ZipInfo(filename, (2020,1,1,0,0,0))
                    info.external_attr = mode << 16
                    info.compress_type = zipfile.ZIP_DEFLATED
                    z.writestr(info, data)
        else:
            with archive.open('wb') as raw, gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as compressed:
                with tarfile.open(fileobj=compressed, mode='w') as tar:
                    for filename, data, mode in members:
                        info = tarfile.TarInfo(filename)
                        info.size, info.mode, info.mtime = len(data), mode, 0
                        tar.addfile(info, io.BytesIO(data))
        record['archives'][archive.name] = hashlib.sha256(archive.read_bytes()).hexdigest()
    if a.linux_packages and not a.test_only:
        for arch, nfpm_arch in (('amd64','amd64'), ('arm64','arm64'), ('arm','arm7')):
            binary = out/('tailcat-linux-'+arch)
            if not binary.is_file():
                continue
            # Keep epoch 1 across future releases so both package managers
            # upgrade installations carrying the historical 0.8.2 label.
            config = {'name':'tailcat-quic', 'epoch':'1', 'arch':nfpm_arch, 'platform':'linux',
                      'version':a.version[1:], 'maintainer':'LiuTangLei',
                      'description':'Independent QUIC/HTTP3-only Tailcat tunnel with BBRv3.',
                      'homepage':'https://github.com/LiuTangLei/tailcat-quic', 'license':'BSD-3-Clause',
                      'conflicts':['tailcat','tailcat-h3'], 'replaces':['tailcat-h3'],
                      'contents':[{'src':str(binary), 'dst':'/usr/bin/tailcat', 'file_info':{'mode':493}}]}
            for doc in ('LICENSE','README.md','INSTALL.md','SECURITY.md','THIRD_PARTY_NOTICES.md'):
                config['contents'].append({'src':str(root/doc),'dst':'/usr/share/doc/tailcat-quic/'+doc,
                                            'file_info':{'mode':420}})
            config_path = out/('nfpm-'+arch+'.json')
            config_path.write_text(json.dumps(config, indent=2)+'\n')
            for fmt in ('deb','rpm'):
                package = out/('tailcat-quic_'+a.version[1:]+'_'+nfpm_arch+'.'+fmt)
                subprocess.run(['go','run','github.com/goreleaser/nfpm/v2/cmd/nfpm@v2.33.1','package',
                                '--config',str(config_path),'--packager',fmt,'--target',str(package)],
                               check=True, env={**os.environ,'GOWORK':'off'})
                record['archives'][package.name] = hashlib.sha256(package.read_bytes()).hexdigest()
    (out/'build.json').write_text(json.dumps(record, indent=2)+'\n')
    if record['archives']:
        (out/'checksums.txt').write_text(''.join(digest+'  '+name+'\n' for name,digest in sorted(record['archives'].items())))
    print('MANIFEST', out/'build.json', flush=True)

if __name__ == '__main__':
    main()
