#!/usr/bin/env python3
"""One-command builder: Ikari Warriors for the Sega Mega Drive / Genesis, from your own copy of the Amiga disk.

    python3 byo/build_ikari.py FLASHTRO.adf [--arcade ikari.zip|p7.3b] [--sega ROM|ZIP] [--out ikari.md] [--work DIR]

Required : the Amiga disk image "Ikari Warriors (1988)(Elite)[cr Flashtro][f 680x0 Flashtro][t +12 Flashtro]" (SHA-1 is checked).
Optional : --arcade   the arcade ROM set (ikari.zip) or its member p7.3b: arcade text font (otherwise a font made from the Amiga one)
           --sega     a Genesis ROM (or zip) with the Sega logo: Altered Beast (USA, Europe), Forgotten Worlds (World) v1.1 or
                      Rambo III (World) v1.1; the logo is checked byte for byte (otherwise the logo screen is black)
Tools    : python3 with numpy, scipy and Pillow; a JDK (java, javac) and the SGDK xgm2tool.jar (MIT) for the tune compiler
           (shipped in THIRD_PARTY/; --xgm2tool or XGM2TOOL use another copy). The game code itself is not compiled: engine/ holds the prebuilt engine ROMs (our code, no game data);
           the build makes the data block from your files and injects it. --rebuild-engine compiles the game code instead (developers):
           that needs clang with the m68k target, llvm-objdump and GNU as for m68k (--gas, package binutils-m68k-linux-gnu).
Nothing is uploaded or fetched; the work folder holds the extracted data and is not meant to be published.
"""

import sys
if sys.version_info < (3, 9):
    sys.exit('build_ikari: Python 3.9 or newer is needed (this is Python %d.%d). Get it from https://www.python.org/downloads/' % sys.version_info[:2])

import argparse, hashlib, io, json, os, re, shutil, subprocess, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)          # repository root (byo/, gen/ live here)
DISK_SHA1 = '13bc8fe4c35ed69cb55c651da21989ee593d4209'
RECIPE = 'byo/recipe_flashtro_only.json'

# Files of the repository the build reads (relative to the repository root).
# the generated tables the engine is compiled against (they hold no game data); the release ships them in engine/iface/
IFACE = ['gdata.h', 'scrdata.h', 'cutdata.h', 'gptr.c', 'gptr_scr.c', 'gptr_cut.c', 'gptr_snd.c']
DEMO = ['build.sh', 'main28.c', 'b3.c', 'screens.c', 'snd.c', 'snddrv.c', 'demoai.c', 'demoai.h', 'demorec.h', 'font.h', 'game.h',
        'hot.s', 'sprites.s', 'gen_cutscene.py', 'gen_data.py', 'gen_demorec.py', 'gen_offsets.py', 'gen_screens.py',
        'gen_snd.py', 'mkinc.py', 'synth_noise.py', 'render_map.py', 'music/amus.py', 'music/mkxgm.py',
        'data/sound/noise_params_a5.json', 'data/sound/noise_params_b0.json', 'demo_rec/rec1.srm', 'demo_rec/rec2.srm',
        'cutscene_src/cs_ent.json']
FILES = (['gen/demo/' + f for f in DEMO] +
         ['gen/m68klink.py', 'gen/snd/drv_xgm2.bin', 'gen/snd/jt/sgdk/xgm2tool/format/LoopFix.java', 'gen/rt/rt_mot.s'] +
         ['byo/' + f for f in ('extract.py', 'inject.py', 'render_sfx.py', 'sfx_frames.json', 'extract_arcade.py',
                               'arcade_font_fallback.py', 'mot2gas.py', 'extract_sega_logo.py', 'segalogo_unpack.py', 'recipe_flashtro_only.json',
                               'render_tracks.py', 'mame_inject.lua', 'mdtracks.py', 'mkblock.py')])


def sha1(b):
    return hashlib.sha1(b).hexdigest()


def die(msg):
    print('build_ikari: ' + msg, file=sys.stderr)
    sys.exit(1)


def run(cmd, cwd=None, quiet=True, what=None, env=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env)
    if r.returncode != 0:
        print(r.stdout[-2000:], r.stderr[-3000:], sep='\n', file=sys.stderr)
        die('step failed: ' + (what or ' '.join(cmd[:3])))
    return r.stdout + r.stderr


BUNDLED_JAR = os.path.join(ROOT, 'THIRD_PARTY', 'xgm2tool.jar')       # SGDK (MIT), shipped with the release
BUNDLED_JAR_SHA256 = 'b676b66b3af27cb546d51f4d3437476b9ceba1fbe5f47b904789ffcb4211bfb3'


def find_tool(name, given, env, fallback=None):
    for c in (given, os.environ.get(env), fallback, shutil.which(name)):
        if c and os.path.isfile(c):
            return os.path.abspath(c)
    return None


def check_tools(args, rebuild):
    miss = []
    for mod in ('numpy', 'scipy', 'PIL'):
        try:
            __import__(mod)
        except ImportError:
            miss.append('python module ' + mod)
    if rebuild and not shutil.which('clang'):
        miss.append('clang')
    elif rebuild:
        r = subprocess.run(['clang', '--target=m68k-unknown-elf', '-mcpu=68000', '-x', 'c', '-c', '-o', os.devnull, '-'],
                           input='int f(void){return 1;}', capture_output=True, text=True)
        if r.returncode:
            miss.append('clang with the m68k target (clang --target=m68k-unknown-elf failed)')
    if rebuild and not shutil.which('llvm-objdump'):
        miss.append('llvm-objdump (LLVM tools)')
    gas = (find_tool('m68k-linux-gnu-as', args.gas, 'GAS') or find_tool('m68k-elf-as', None, 'GAS')) if rebuild else None
    if rebuild and not gas:
        miss.append('GNU as for m68k (m68k-linux-gnu-as, package binutils-m68k-linux-gnu): give --gas or set GAS')
    jar = find_tool('xgm2tool.jar', args.xgm2tool, 'XGM2TOOL', BUNDLED_JAR)
    if not jar:
        miss.append('xgm2tool.jar (SGDK, MIT): it should be in THIRD_PARTY/ (release folder incomplete); or give --xgm2tool / set XGM2TOOL')
    elif os.path.abspath(jar) == os.path.abspath(BUNDLED_JAR) and hashlib.sha256(open(jar, 'rb').read()).hexdigest() != BUNDLED_JAR_SHA256:
        die('THIRD_PARTY/xgm2tool.jar is not the expected file (SHA-256 mismatch): get a fresh copy of the release')
    for j in ('java', 'javac'):
        if not shutil.which(j):
            miss.append(j + ' (a JDK)')
    if miss:
        die('missing tools:\n  - ' + '\n  - '.join(miss))
    return gas, jar


P7_SHA1 = '6c07323cc243df4c5c30bc0daedbff3887309f65'

# the arcade set MAME needs for --mdplus (MAME's ikari set, "Ikari Warriors (US JAMMA)"; the other versions' program ROMs differ): file name, CRC32, SHA-1. MAME finds the files by checksum, so the names in
# your zip can differ (older sets use 1.rom ... 20.rom), and a merged set that also holds the clones works too.
IKARI_SET = [
    ('1.4p', '52a8b2dd', 'a896387d68ed9a55c313bdb81acdf8d68b7a1264'), ('2.8p', '45364d55', '323b998f782a4681ceb18016c5fb0fa1d6361aac'),
    ('3.7k', '56a26699', 'e9ccb27f1e711e4648fdfe3c7ff956038d3e101c'), ('a6002-1.1k', 'b9bf2c2c', '8eb62152dcb04f463baf6ec2a66148eb947403ef'),
    ('a6002-2.2l', '0703a770', '62861ef4987003d4965ef5018ccdf7157981d939'), ('a6002-3.1l', '0a11cdde', 'faae17398341317e7afbd06b903b8e9e65967bf1'),
    ('p7.3b', 'a7eb4917', '6c07323cc243df4c5c30bc0daedbff3887309f65'), ('p8.3d', '9827c14a', 'b54dcee95c6f6e46c187a117b4e7aaf1c0ece6c6'),
    ('p9.3f', '545c790c', '7738738f4a1343b04efd029ecaefac74010451f0'), ('p10.3h', 'ec9ba07e', '6b492b2cd7b8cca948ce39c3450f1cc153f41d90'),
    ('p11.4m', '5c75ea8f', '4e8ee56a2dbeb9ac2dd74bc584dba29433d91ae0'), ('p12.4p', '95138498', '8ac3d2cd793312434b9ffb8c47c30473f713e0e8'),
    ('p13.4r', '315383d7', '1c1c5931e3447c4dcbd54fc8ae383b03cb5fbf5b'), ('p14.2m', '3293fde4', '3e2f0fa00c22f1c0c1427d8d3de57dd9ec7682a9'),
    ('p15.2p', '65a61c99', '767694c919180de208b6211b593db68fc5a66ff1'), ('p16.2r', 'e9b03e07', '124e5328a965ea2af28c4d74934a82394a2ffd72'),
    ('p17.4d', 'e0dba976', '5a8f14f7a199b5fb1862debda0bceee42cddac59'), ('p18.2d', '24947d5f', 'ffd18074ced8171c9da56c839e8289afc29af2c9'),
    ('p19.4b', '9ee59e91', 'fe51d13ab73cb596a233669e304b2be66f9becae'), ('p20.2b', '5da7ec1a', '4b212c1dfe4c18eced90ee3a783e7edf8d23c906'),
]


def missing_set_files(path):
    """The IKARI_SET files that are not in the zip (matched by SHA-1, whatever their names)."""
    z = zipfile.ZipFile(path)
    have = set()
    for i in z.infolist():
        if i.file_size <= 65536:
            have.add(sha1(z.read(i)))
    return [n for n, crc, s in IKARI_SET if s not in have]
   # arcade text-font ROM (p7.3b; some sets name it 7.rom)


def read_arcade_font_rom(path):
    """The 16 KB text-font ROM from the zip (any member name; found by its SHA-1), or the file itself."""
    if zipfile.is_zipfile(path):
        z = zipfile.ZipFile(path)
        for i in z.infolist():
            if i.file_size == 16384:
                b = z.read(i)
                if sha1(b) == P7_SHA1:
                    return b
        return None
    b = open(path, 'rb').read()
    return b if sha1(b) == P7_SHA1 else None


def stage_sources(W, EX, jar):
    """Copy the files the build reads into the scratch folder W, putting the real folders in place of the @WORK@ / @XGM2TOOL@ placeholders."""
    for f in FILES:
        src = os.path.join(ROOT, f)
        if not os.path.isfile(src):
            die('repository file missing: ' + f)
        dst = os.path.join(W, f)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if f.endswith(('.py', '.sh')):     # the scripts carry the placeholders @WORK@ and @XGM2TOOL@ for their folders; point them at the work folder
            t = open(src, encoding='utf-8').read()
            # one pass with placeholders, so a replacement path that itself contains a token is not rewritten twice;
            # paths are written with forward slashes (they work on Windows too, and a backslash would be an escape in a Python string)
            fw = lambda p: p.replace('\\', '/')
            subs = [('@XGM2TOOL@', fw(jar)),
                    ('@WORK@/ikari/', fw(EX) + '/ikari/'), ('@WORK@', fw(W))]
            for i, (a, _) in enumerate(subs):
                t = t.replace(a, '\0%d\0' % i)
            for i, (_, b) in enumerate(subs):
                t = t.replace('\0%d\0' % i, b)
            open(dst, 'w', encoding='utf-8', newline='\n').write(t)
        else:
            shutil.copy(src, dst)


SEGA_MD5 = {'2ed5293e46abe1e74edeb96da0e7a618': 'Altered Beast (USA, Europe)',
            'c4b93e3420db39c312c2b4ba2b2a493f': 'Forgotten Worlds (World) v1.1',
            'd0140fde92f051cde0b986b854f28e99': 'Rambo III (World) v1.1'}
SCAN_MAX = 16 * 1024 * 1024        # larger files are never read when looking for your files
ROM_EXT = ('.md', '.bin', '.gen', '.smd')


def ask(question):
    """y/N question; None when nobody can answer (no keyboard, e.g. Docker without -it), False on Enter or anything but y."""
    if not sys.stdin.isatty():
        return None
    try:
        a = input(question + ' [y/N] ')
    except EOFError:
        return False
    return a.strip().lower().startswith('y')


def find_files(folders, skip):
    """Look through the files directly in these folders (not subfolders) and recognise them by checksum, never by name.
    Returns disks [path], disks inside zips [(zip, member)], arcade sets [(path, font ROM present, set files found)] and
    Sega ROMs [(path, name)]. Nothing is changed or copied."""
    disks, disks_zip, arcade, sega = [], [], [], []
    seen = set()
    set_sha = set(s for n, c, s in IKARI_SET)
    for d in folders:
        try:
            names = sorted(os.listdir(d))
        except OSError:
            continue
        for n in names:
            p = os.path.abspath(os.path.join(d, n))
            if p in seen or p in skip or not os.path.isfile(p):
                continue
            seen.add(p)
            ext = os.path.splitext(n)[1].lower()
            try:
                size = os.path.getsize(p)
                if size > SCAN_MAX:
                    continue
                if ext == '.adf':
                    if size == 901120 and sha1(open(p, 'rb').read()) == DISK_SHA1:
                        disks.append(p)
                elif ext == '.zip' and zipfile.is_zipfile(p):
                    z = zipfile.ZipFile(p)
                    shas = set()
                    for i in z.infolist():
                        if i.file_size <= 65536:
                            shas.add(sha1(z.read(i)))
                        elif i.file_size == 901120 and sha1(z.read(i)) == DISK_SHA1:
                            disks_zip.append((p, i.filename))
                        elif i.file_size <= 4 * 1024 * 1024 and i.filename.lower().endswith(ROM_EXT):
                            m = hashlib.md5(z.read(i)).hexdigest()
                            if m in SEGA_MD5:
                                sega.append((p, SEGA_MD5[m]))
                    nset = len(shas & set_sha)
                    if nset:
                        arcade.append((p, P7_SHA1 in shas, nset))
                elif ext in ROM_EXT and size <= 4 * 1024 * 1024:
                    m = hashlib.md5(open(p, 'rb').read()).hexdigest()
                    if m in SEGA_MD5:
                        sega.append((p, SEGA_MD5[m]))
            except (OSError, zipfile.BadZipFile, RuntimeError, NotImplementedError):
                continue            # unreadable, encrypted or an unusual zip: not one of ours
    return disks, disks_zip, arcade, sega


def find_mame(given):
    """MAME: --mame / MAME, the PATH, then on Windows the mame folder in the build folder (where the offered winget
    command puts it), C:\\MAME and Program Files\\MAME."""
    c = [given, os.environ.get('MAME'), shutil.which('mame')]
    if os.name == 'nt':
        c += [os.path.join(ROOT, 'mame', 'mame.exe'), r'C:\MAME\mame.exe',
              os.path.join(os.environ.get('ProgramFiles', r'C:\Program Files'), 'MAME', 'mame.exe')]
    for x in c:
        if x and (os.path.isfile(x) or shutil.which(x)):
            return os.path.abspath(x) if os.path.isfile(x) else shutil.which(x)
    return None


def offer_mame():
    """Show the command that installs MAME on this system and ask before running it. Returns True if it ran."""
    if os.name == 'nt':
        # MAME's winget package is its self-extracting download: --location says where to unpack it (otherwise winget asks)
        cmd, page = (['winget', 'install', '-e', '--id', 'MAMEdev.MAME', '--location', os.path.join(ROOT, 'mame')]
                     if shutil.which('winget') else None), 'https://www.mamedev.org/'
    elif sys.platform == 'darwin':
        cmd, page = (['brew', 'install', 'mame'] if shutil.which('brew') else None), 'https://formulae.brew.sh/formula/mame'
    else:
        cmd, page = (['sudo', 'apt-get', 'install', '--no-install-recommends', 'mame'] if shutil.which('apt-get') else None), 'https://www.mamedev.org/'
    print('')
    print('MAME is missing (tested with 0.261 and 0.289).')
    print('  Download page: ' + page)
    if not cmd:
        return False
    print('  Command:       ' + ' '.join('"%s"' % a if ' ' in a else a for a in cmd))
    if not ask('Run this command now?'):
        return False
    subprocess.run(cmd)
    return True


def main():
    ap = argparse.ArgumentParser(description='Build Ikari Warriors for the Mega Drive from your own Amiga disk image.')
    ap.add_argument('disk', nargs='?', help='Flashtro f 680x0 t 12 disk image (.adf); if left out, the build looks for it in this folder')
    ap.add_argument('--arcade', help='arcade ikari.zip or p7.3b (optional: arcade text font)')
    ap.add_argument('--sega', help='Genesis ROM or zip with the Sega logo (optional)')
    ap.add_argument('--unlimited', action='store_true', help='debug build: unlimited lives and section warp')
    ap.add_argument('--out', default='ikari.md', help='output ROM (default ikari.md)')
    ap.add_argument('--work', default='ikari_work', help='scratch folder (default ikari_work; deleted and recreated)')
    ap.add_argument('--mdplus', action='store_true', help='also make the MD+ CD-audio tracks next to the ROM: renders the music with MAME (needs --arcade ikari.zip)')
    ap.add_argument('--mame', help='MAME program for --mdplus (default: MAME on the PATH; on Windows also the mame folder here, or C:\\MAME)')
    ap.add_argument('--rebuild-engine', action='store_true', help='compile the game code yourself (needs clang with the m68k target and GNU as) instead of using the prebuilt engine in engine/')
    ap.add_argument('--save-engine', metavar='DIR', help='with --rebuild-engine: also copy the engine ROM and its data layout to DIR (this is how engine/ is made; the files hold no game data)')
    ap.add_argument('--gas'); ap.add_argument('--xgm2tool')
    args = ap.parse_args()

    for label, f in (('disk image', args.disk), ('arcade file', args.arcade), ('Sega ROM', args.sega)):
        if f and not os.path.isfile(f):
            die('%s not found: %s' % (label, f))

    # files you did not name are looked for in this folder (and the output folder), and recognised by checksum only
    if not (args.disk and args.arcade and args.sega) and not os.environ.get('IKARI_NO_SEARCH'):   # IKARI_NO_SEARCH=1: release checks of the builds without the optional files
        here = os.getcwd()
        folders = [here, os.path.dirname(os.path.abspath(args.out))]
        skip = set(os.path.abspath(f) for f in (args.disk, args.arcade, args.sega, args.out) if f)
        print('0/6 looking for your files in %s' % here)
        disks, disks_zip, arcade, sega = find_files(folders, skip)
        if not args.disk:
            if disks:
                args.disk = disks[0]
                print('    disk image: %s (SHA-1 checked)' % os.path.basename(args.disk))
            elif disks_zip:
                die('the disk image is inside %s (%s): unzip it into this folder and run this again' % disks_zip[0])
            else:
                die('no disk image given, and none found in %s. Put the disk image (901,120 bytes, SHA-1 %s) in this folder, '
                    'or give its name.' % (here, DISK_SHA1))
        if not args.arcade:
            fonts = [a for a in arcade if a[1]]
            best = ([a for a in fonts if a[2] == len(IKARI_SET)] or fonts or [None])[0]
            if best:
                args.arcade = best[0]
                print('    arcade set: %s: font ROM (p7.3b) found, so the arcade font will be used' % os.path.basename(best[0]))
                if best[2] == len(IKARI_SET):
                    print('        all %d files of the US JAMMA set found, so the arcade music (MD+) can be made' % len(IKARI_SET))
                else:
                    print('        MD+ needs all %d files of the US JAMMA set: %d found, missing %s'
                          % (len(IKARI_SET), best[2], ', '.join(missing_set_files(best[0]))))
            else:
                print('    arcade set: none found, so the Amiga font will be used')
            for a in arcade:
                if not a[1] and a[0] != args.arcade:
                    print('        %s has some arcade files but not the font ROM p7.3b: it is not the US JAMMA set '
                          '(MAME\'s ikari)' % os.path.basename(a[0]))
        if not args.sega:
            if sega:
                args.sega = sega[0][0]
                print('    Sega ROM: %s (%s, MD5 checked)' % (os.path.basename(args.sega), sega[0][1]))
            else:
                print('    Sega ROM: none found, so the logo screen will be black')

    if not args.disk:
        die('no disk image given')
    adf = open(args.disk, 'rb').read()
    if sha1(adf) != DISK_SHA1:
        die('this is not the expected disk image (SHA-1 %s, expected %s). It must be the Flashtro f 680x0 t 12 version.'
            % (sha1(adf), DISK_SHA1))

    if not args.mdplus and args.arcade and zipfile.is_zipfile(args.arcade) and not missing_set_files(args.arcade):
        a = ask('Also make the arcade music for MD+? It needs MAME and takes a few minutes.')
        if a:
            args.mdplus = True
        elif a is None:
            print('    the arcade music (MD+) is not made: add --mdplus for it')

    if args.mdplus:   # checked before the build starts, so a missing file does not stop it halfway
        if not (args.arcade and zipfile.is_zipfile(args.arcade)):
            die('--mdplus needs the arcade set ikari.zip (MAME\'s ikari, "Ikari Warriors (US JAMMA)"): none given or found')
        miss = missing_set_files(args.arcade)
        if miss:
            die('--mdplus: %s does not hold all the files of MAME\'s ikari set, "Ikari Warriors (US JAMMA)", which MAME runs to record the music. Missing (CRC32): %s. The full list is in byo/README_BYO.md.'
                % (args.arcade, ', '.join('%s (%s)' % (n, c) for n, c, s in IKARI_SET if n in miss)))
        mame = find_mame(args.mame)
        if not mame and args.mame:
            die('MAME not found: %s' % args.mame)
        if not mame and offer_mame():
            mame = find_mame(None)
        if not mame:
            die('the arcade music (MD+) needs MAME. Nothing was installed: install it (see above), then run this again.')
        args.mame = mame
        print('    MAME: %s' % mame)
        try:
            v = subprocess.run([args.mame, '-version'], capture_output=True, text=True, timeout=60).stdout.strip()
        except Exception:
            v = ''
        m = re.match(r'0\.(\d+)', v)
        if not m:
            print('    note: could not read the MAME version (%s); the music was tested with MAME 0.261 and 0.289' % (v or 'no answer'))
        elif int(m.group(1)) < 261:
            print('    note: this is MAME 0.%s; the music was tested with MAME 0.261 and 0.289, so an older one may not work' % m.group(1))
    eng = os.path.join(ROOT, 'engine', 'ikari_engine_unlimited.bin' if args.unlimited else 'ikari_engine.bin')
    lay = os.path.join(ROOT, 'engine', 'data_layout.json')
    rebuild = args.rebuild_engine
    if not rebuild and not (os.path.isfile(eng) and os.path.isfile(lay)):
        die('the prebuilt engine (engine/ikari_engine.bin) is missing: use the release download, which includes it, or build it (see "Building the engine yourself" in byo/README_BYO.md)')
    gas, jar = check_tools(args, rebuild)
    out_rom = os.path.abspath(args.out)
    W = os.path.abspath(args.work)
    if os.path.exists(W):
        shutil.rmtree(W)
    os.makedirs(W)
    EX = os.path.join(W, 'ex')
    print('1/6 copying sources')
    stage_sources(W, EX, jar)
    D = os.path.join(W, 'gen/demo')

    print('2/6 reading your disk')
    out = run([sys.executable, os.path.join(W, 'byo/extract.py'), args.disk, os.path.join(W, RECIPE), EX], what='disk extraction')
    print('    ' + out.strip().splitlines()[-1])

    print('3/6 optional inputs')
    if args.arcade:
        data = read_arcade_font_rom(args.arcade)
        if data is None:
            die('the arcade text-font ROM p7.3b (16 KB, SHA-1 %s) was not found in %s. It is in the US versions of the set, such as MAME\'s ikari, "Ikari Warriors (US JAMMA)"; the Japanese version has a different font.' % (P7_SHA1, args.arcade))
        p = os.path.join(W, 'p7.3b'); open(p, 'wb').write(data)
        run([sys.executable, os.path.join(W, 'byo/extract_arcade.py'), p, EX], what='arcade font')
        print('    arcade font: from your arcade ROM')
    else:
        run([sys.executable, os.path.join(W, 'byo/arcade_font_fallback.py'), os.path.join(EX, 'demo/data/hud/font_16x8_4bpp.bin'), EX],
            what='fallback font')
        print('    arcade font: none given, using the Amiga font')
    if args.sega:
        r = subprocess.run([sys.executable, os.path.join(W, 'byo/extract_sega_logo.py'), args.sega, EX], capture_output=True, text=True)
        msg = (r.stdout + r.stderr).strip().splitlines()
        print('    sega logo: ' + (msg[-1] if msg else 'done'))
    else:
        print('    sega logo: none given (the logo screen will be black)')

    for sub in ('data/screens', 'data/hud', 'cutscene_src', 'data/sega'):
        s = os.path.join(EX, 'demo', sub)
        if os.path.isdir(s):
            os.makedirs(os.path.join(D, sub), exist_ok=True)
            for f in os.listdir(s):
                shutil.copy(os.path.join(s, f), os.path.join(D, sub, f))
    # the logo screen builder reads this file; its absence is handled (black screen)

    print('4/6 tune compiler')
    jt = os.path.join(W, 'gen/snd/jt')
    run(['javac', '-cp', jar, '-d', jt, os.path.join(jt, 'sgdk/xgm2tool/format/LoopFix.java')], what='javac LoopFix')
    if rebuild:
        rt_src, rt_o = os.path.join(W, 'gen/rt/rt_mot.s'), os.path.join(W, 'gen/rt/rta.o')
        run([sys.executable, os.path.join(W, 'byo/mot2gas.py'), rt_src, rt_src + '.gas.s'], what='syntax conversion (runtime helpers)')
        run([gas, '-m68000', '--register-prefix-optional', '-o', rt_o, rt_src + '.gas.s'], what='GNU as (runtime helpers)')
    run([sys.executable, 'mkxgm.py'], cwd=os.path.join(D, 'music'), what='tune conversion')

    print('5/6 building the ROM' + (' (compiling the game code)' if rebuild else ''))
    if rebuild:
        cmd = ['bash', 'build.sh', 'main28.c', os.path.join(W, 'ikari.md')] + (['-DUNLIM'] if args.unlimited else [])
        env = dict(os.environ, IKARI_GAS=gas)
        out = run(cmd, cwd=D, what='build.sh', env=env)
        if args.save_engine:
            os.makedirs(args.save_engine, exist_ok=True)
            shutil.copy(os.path.join(W, 'ikari_engine.md'), os.path.join(args.save_engine, 'ikari_engine_unlimited.bin' if args.unlimited else 'ikari_engine.bin'))
            shutil.copy(os.path.join(D, 'data_layout.json'), os.path.join(args.save_engine, 'data_layout.json'))
            print('    engine saved to ' + args.save_engine)
    else:
        print('    using the prebuilt engine ' + os.path.basename(eng))
        py = sys.executable
        fwW = W.replace('\\', '/')
        steps = [[py, 'gen_data.py'], [py, 'synth_noise.py', 'synth', 'a5'], [py, 'synth_noise.py', 'synth', 'b0'],
                 [py, os.path.join(W, 'byo/render_sfx.py'), os.path.join(EX, 'ikari/ram_r1000.bin'), os.path.join(W, 'byo/sfx_frames.json'), 'data/sound'],
                 [py, 'gen_snd.py'], [py, 'gen_screens.py'], [py, 'gen_cutscene.py'],
                 [py, os.path.join(W, 'byo/mkblock.py'), lay, 'data_block.bin', 'gdata.c', 'scrdata.c', 'cutdata.c', 'snddata.c'],
                 [py, os.path.join(W, 'byo/inject.py'), eng, 'data_block.bin', lay, os.path.join(W, 'ikari.md')]]
        for st in steps[:7]:
            run(st, cwd=D, what=os.path.basename(st[1]))
        # the engine was compiled against these generated tables (cell numbers, counts, pointer tables): data made from other tables
        # would be read at the wrong places (seen: the title's bullet tip and muzzle flashes drawn from the wrong cells)
        txt = lambda f: open(f, 'rb').read().replace(b'\r\n', b'\n')   # Python writes CRLF on Windows
        bad = [n for n in IFACE if txt(os.path.join(D, n)) != txt(os.path.join(ROOT, 'engine', 'iface', n))]
        if bad:
            die('the data made from your files does not match the prebuilt engine (%s differ from engine/iface/). '
                'The engine must be built again from this repository (see byo/README_BYO.md).' % ', '.join(bad))
        for st in steps[7:]:
            run(st, cwd=D, what=os.path.basename(st[1]))
        out = 'linked'
    if 'linked' not in out:
        print(out[-1500:])
        die('the build did not report a linked ROM')
    shutil.copy(os.path.join(W, 'ikari.md'), out_rom)

    print('6/6 checking')
    rom = open(out_rom, 'rb').read()
    ok = rom[0x100:0x110].startswith(b'SEGA')
    print('    %s: %d bytes, header %s, MD5 %s' % (out_rom, len(rom), 'ok' if ok else 'MISSING', hashlib.md5(rom).hexdigest()))
    if not ok:
        die('ROM header missing')
    if args.mdplus:
        print('7/7 MD+ tracks (MAME)')
        ren = os.path.join(W, 'mdplus_renders'); outd = os.path.dirname(out_rom)
        run([sys.executable, '-I', os.path.join(W, 'byo/render_tracks.py'), os.path.abspath(args.arcade), ren, '--mame', args.mame], quiet=False, what='MAME render')
        run([sys.executable, '-I', os.path.join(W, 'byo/mdtracks.py'), outd, os.path.splitext(os.path.basename(out_rom))[0]], quiet=False, what='MD+ tracks', env=dict(os.environ, IKARI_REN=ren))
        print('    ikari_mdplus_01..05.wav and a .cue named after the ROM are in %s' % outd)
        print('    Keep the ROM, the .cue file and the five .wav files together in the same folder.')
    print('Done. The folder %s holds data extracted from your disk: do not publish it.' % W)
    if not os.environ.get('IKARI_WRAPPED'):   # the build scripts (macOS, Ubuntu, Windows) list the files themselves; Docker has no script, so list them here
        listed = [out_rom]
        if args.mdplus:
            outd = os.path.dirname(out_rom)
            listed += [os.path.splitext(out_rom)[0] + '.cue'] + [os.path.join(outd, f) for f in os.listdir(outd) if re.match(r'ikari_mdplus_0\d\.wav$', f)]
        print('---')
        for f in sorted(listed):
            print('%10d  %s' % (os.path.getsize(f), f))


if __name__ == '__main__':
    main()
