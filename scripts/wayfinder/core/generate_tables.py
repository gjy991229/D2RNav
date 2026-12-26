"""Regenerate the compact Wayfinder core tables from the frozen HD13 source.

The original 87 room models, their ordering and their observation and
verification coordinates are preserved. The Act I carry offsets are folded into the lattice and redundant
successor coordinates are omitted from the Act III and IV models. The generated
include lets normal builds run without Python FLINT.
"""
from pathlib import Path
import argparse
import re
import struct
import sys

import numpy as np

ART = Path(__file__).resolve().parents[3] / 'artifacts'
try:
    from flint import fmpz_mat
except ImportError:
    sys.path.insert(0, str(ART / 'black-marsh-direction/lib/vendor'))
    from flint import fmpz_mat

C = 0x6ac690c5
B = 1 << 32
M = C * B - 1


def read_hd13(path):
    src = path.read_text(encoding='utf8')
    def numbers(s):
        return [int(v) for v in re.findall(r'(\d+)u', s)]

    def constants(name):
        return numbers(src.split(name+'[')[1].split('};')[0])

    def shared(source, name, start=0):
        result = []
        for i, row in re.findall(r'^'+name+r'\[(\d+)\]=uint4\(([^)]+)\);', source, re.M):
            assert int(i) == start + len(result)//4
            result.extend(numbers(row))
        return result

    # In HD13 the first 1,976 words of lookup have two mutually exclusive
    # meanings. Late towns use this space for the additional lattice bases.
    _, late = src.split('if(townFace>=6){')
    matrices, rest = late.split('}else{',1)
    mat = constants('matrixWords') + shared(matrices, 'lookup')
    meta = constants('campMeta')
    info = shared(src, 'ruleInfo')
    rooms = shared(rest, 'lookup') + shared(rest, 'spill')
    guards = shared(src, 'working', 128)
    assert (len(mat), len(meta), len(info), len(rooms), len(guards)) == (16083,56,524,2772,1100)
    return mat, meta, info, rooms, guards


def pack(values, scale):
    ints = [round(float(v)*scale) for v in values]
    assert all(-32768 <= v < 32768 for v in ints)
    if len(ints) & 1:
        ints.append(0)
    return [(lo & 65535) | ((hi & 65535) << 16) for lo,hi in zip(ints[::2],ints[1::2])]


def basis(obs, compact):
    # A missing successor t+1 only contributes B*n[t+1] modulo q[t].
    # When q[t] divides B, that term is identically zero. Keep every observed
    # time, but omit these unobserved successors rather than searching them.
    ts = sorted(set(obs) | {t+1 for t,(q,_) in obs.items() if not compact or B%q})
    m = len(ts)
    mod = [obs.get(t, (1,0))[0] for t in ts]
    power = [pow(C,t,M) for t in ts]
    bias = [p*666*B%M for p in power]

    def delta(values):
        # Always use the physical next RNG step, even when ts skips it.
        return [((v*C%M)*B-v)//M if t in obs else 0 for t,v in zip(ts,values)]

    slope, offset = delta(power), delta(bias)
    rows = []
    vec = []
    for j in range(m+1):
        x = int(j==m)
        n = [0]*(m+1)
        for i in reversed(range(m)):
            n[i] = (B*n[i+1]-slope[i]*x)%mod[i]+mod[i]*int(i==j)
        rows.append([(a*x-M*k)*B for a,k in zip(power,n)]+[x*M])
    reduced = fmpz_mat(rows).lll(delta=.99)
    weights = [int(reduced[j,m])//M for j in range(m+1)]
    lattice = np.array([[int(reduced[j,i])/(M*B) for i in range(m+1)] for j in range(m+1)]).T
    q,r = np.linalg.qr(lattice)
    for i,t in enumerate(ts):
        d = mod[i]
        vec.append(obs[t][1] | (d<<10) | ((B%d)<<15) | ((offset[i]%d)<<20) if t in obs else 0)
    words = [w & 0xffffffff for w in weights]
    words += [struct.unpack('<I', struct.pack('<f', x/M))[0] for x in bias] + [0]
    words += pack(q.T.ravel(),32767)
    words += pack((r[i,k] for i in range(m+1) for k in range(i,m+1)),4096)
    return words, vec


def emit_array(name, values):
    return f'static const uint {name}[{len(values)}]={{' + ','.join(f'{v}u' for v in values) + '};'


def vector_rows(values):
    v = values + [0]*(-len(values)%4)
    return ['uint4('+','.join(f'{u}u' for u in v[j:j+4])+')'
            for j in range(0,len(v),4)]


def stores(name, values, base=0):
    return [f'  {name}[{base+i}]={row};' for i,row in enumerate(vector_rows(values))]


def camp_basis(tags, original):
    """Represent unknown mod-3 offsets as lattice generators, not 27 jobs.

    For a consecutive sequence of draws, each unknown terminal carry shifts
    every residue in the run by 4*b modulo 12. A vector of 4 on that run
    generates exactly those three shifts since each axis has period 12.
    The selected tile set and all final full-room checks stay unchanged.
    """
    selected = {v & 1023 for v in original}
    row = [((v>>10)&255, v&1023) for v in tags if (v&1023) in selected]
    assert len(row) == len(original) and sorted(row) == row
    n = len(row)+1
    steps = [t for t,p in row]
    groups = [i for i,t in enumerate(steps) if i==0 or t!=steps[i-1]+1]
    mult = [pow(C,t,M)*pow(12,-1,M)%M for t in steps]
    lattice = [[0]*n for _ in range(n)]
    lattice[-1] = [v*12*B for v in mult]+[M]
    for i in range(n-1):
        lattice[i][i] = 12*M*B
    for start,end in zip(groups,groups[1:]+[n-1]):
        lattice.append([4*M*B*int(start<=j<end) for j in range(n)])
    reduced = fmpz_mat(lattice).lll(delta=.99)
    rows = [[int(reduced[i,j]) for j in range(n)] for i in range(len(lattice))]
    rows = [v for v in rows if any(v)]
    assert len(rows)==n
    q,r = np.linalg.qr(np.array(rows,dtype=float).T/(M*B))
    phase = [((666*B*v)%M)*12/M for v in mult]
    words = [(v[-1]//M)&0xffffffff for v in rows]
    words += [struct.unpack('<I',struct.pack('<f',p))[0] for p in phase]+[0]
    words += pack(q.T.ravel(),32767)
    words += pack((r[i,j] for i in range(n) for j in range(i,n)),4096)
    vec = [p | (int(i in groups)<<12) for i,(t,p) in enumerate(row)]
    assert all(v & 1023 for v in vec)
    return words,vec


def generate(path):
    mat, meta, info, rooms, guards = read_hd13(path)
    new_meta, body = [], []
    qr_rows, qr_ranges = [], []
    info_size = 0
    changed = 0
    hint_offsets, hints = [], []
    for f in range(8):
        # Once the anchor is known, only one orientation is reachable.
        rules, primary, check, weights_qr = [], [], [], []
        start, count, g, num, length, tick, guard_tick = meta[7*f:7*f+7]
        check.extend(guards[g:g+num*length])
        if f == 3:
            # Live A1 trace 0x55a7cefa. Only the first boundary draw ran.
            steps = (46,47,51,52,54,55,59,60,65,66,67,68)
            assert length == len(steps)
            check.extend((tag & ~(255 << 10)) | (step << 10)
                         for tag, step in zip(check[:length], steps))
            num += 1
        if f == 4:
            # Both Lut west captures match the existing 22 primary tiles.
            # The second room draws its 14 variants at these RNG steps.
            steps = (11,12,13,14,19,22,30,38,43,44,45,52,53,54)
            assert length == len(steps)
            row = [(tag & ~(255 << 10)) | (step << 10)
                   for tag, step in zip(check[:length], steps)]
            assert all(row != check[i:i+length] for i in range(0,len(check),length))
            check.extend(row)
            num += 1
        new_meta.extend((len(rules)//6,count,0,num,length,tick,guard_tick))
        for j in range(start,start+count):
            off,n,src,size,refs,aux = info[j*6:j*6+6]
            assert refs == n-1
            tags = rooms[src:src+size]
            vec = rooms[src+size:src+size+refs]
            end = off+2*n+(n*n+1)//2+(n*(n+1)+3)//4
            words = mat[off:end]
            if f<4:
                words, vec = camp_basis(tags,vec)
            elif f in (5,6):
                ids = {v&1023 for v in vec if v}
                obs = {(t>>10)&255:(t>>18,t&1023) for t in tags if (t&1023) in ids}
                # First reproduce the prior model exactly. This also
                # guards the FLINT and QR conventions of the build host.
                assert basis(obs,False) == (words,vec), j
                words, vec = basis(obs,True)
                changed += len(vec) != n-1
                n = len(vec)+1
            assert 6 < n <= 17  # four float4 vectors cover the upper triangle tail
            rules.extend((len(weights_qr),n,len(primary),size,n-1,aux))
            # Initial phase offsets are read once per search. Keeping them
            # with the model removes every shared fallback in the QR loop.
            primary.extend(tags+vec+words[n:2*n-1])
            weights_qr.extend(words[:n]+words[2*n:])
        if f<4:
            hint_offsets.append(len(hints))
            hints.extend(t & 1023 for t in primary[:rules[3]])
        # The 4-wide QR tail can fetch four words past the final row.
        # These zeroes belong to each face because the LDS storage is reused.
        weights_qr.extend([0]*4)
        assert len(primary) <= 192*4
        assert len(check) <= (256-192)*4
        assert len(weights_qr) <= (1152-256)*4
        info_size = max(info_size, (len(rules)+3)//4)
        body.append(f' if(townFace=={f}){{')
        body.extend(stores('ruleInfo',rules))
        body.extend(stores('lookup',primary))
        body.extend(stores('lookup',check,192))
        body.extend(['  return;', ' }'])
        # Thousands of inline stores forced long branches on gfx1032 for
        # Acts IV and V. Keep each padded face intact in a constant array.
        rows = vector_rows(weights_qr)
        qr_ranges.append(f' if(f=={f}){{at={len(qr_rows)};n={len(rows)};}}')
        qr_rows.extend(rows)
    hint_offsets.append(len(hints))
    assert changed==23
    counts = new_meta[1::7]
    assert len(counts) == 8 and sum(counts) == 87 and all(0 < n < 16 for n in counts)
    model_counts = sum(n << (4*f) for f,n in enumerate(counts))
    # Keep per-orientation control values in immediate words. The driver
    # must never use a zero table entry for a job count or a guard length.
    def packed_column(name, index):
        values = new_meta[index::7]
        assert len(values)==8 and all(0 < x < 256 for x in values)
        lo,hi = struct.unpack('<II',bytes(values))
        return f'uint {name}(uint f){{return ((f<4?0x{lo:08x}u:0x{hi:08x}u)>>(8*(f&3)))&255;}}'
    return '\n'.join([
        '// Generated by generate_tables.py. One town per dispatch, HD13 observation order.',
        '#define WAYFINDER_LOCAL_PHASES 1',
        packed_column('guardCount',3),
        packed_column('guardSize',4),
        packed_column('primaryTick',5),
        packed_column('guardTick',6),
        emit_array('campOffsets',hint_offsets),
        emit_array('campPositions',hints),
        f'uint modelCount(uint f){{return (0x{model_counts:08x}u>>(4*f))&15;}}',
        '// Occupancy runs first. The selected primary, guard and QR tables then',
        '// start at rows 0, 192 and 256. The publisher reuses two 576-row halves.',
        f'groupshared uint4 lookup[1152],ruleInfo[{info_size}];',
        '#define WORK_AT(i) lookup[576+(i)]',
        'uint ruleAt(uint i){return ruleInfo[i>>2][i&3];}',
        'uint matrixAt(uint i){return lookup[256+(i>>2)][i&3];}',
        'void loadTownRules(uint townFace){',*body,'}',
        'uint getroomWords(uint k){return lookup[k>>2][k&3];}',
        'uint getguardWords(uint k){return lookup[192+(k>>2)][k&3];}',
        '',
        f'static const uint4 qrRows[{len(qr_rows)}]={{',
        ',\n'.join(qr_rows),
        '};',
        '// Copy only the selected orientation to the original contiguous LDS addresses.',
        '// This is called uniformly by all 128 threads after the hot-grid decision.',
        'void loadTownQR(uint f,uint lane){',
        ' uint at=0,n=0;',
        *qr_ranges,
        '',
        ' [loop]for(uint j=lane;j<n;j+=WORKERS)lookup[256+j]=qrRows[at+j];',
        '}',
        ''
    ])


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source', type=Path, default=ART/'WayfinderHD13/town.hlsli')
    cli.add_argument('--out', type=Path, default=Path(__file__).resolve().parent/'seed/tables.hlsli')
    args = cli.parse_args()
    output = generate(args.source)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(output,encoding='utf8',newline='\n')
    print(args.out, '8 local QR tables, 87 models, 23 reduced')
