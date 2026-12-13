"""Disassembler bytecode Java minimal tapi lengkap."""
import struct, sys

def parse(path):
    d = open(path, 'rb').read()
    assert d[:4] == b'\xca\xfe\xba\xbe', 'bukan class'
    p = 8
    count = struct.unpack_from('>H', d, p)[0]; p += 2
    cp = {}
    idx = 1
    while idx < count:
        tag = d[p]; p += 1
        if tag == 1:
            ln = struct.unpack_from('>H', d, p)[0]; p += 2
            cp[idx] = ('utf8', d[p:p+ln].decode('utf-8', 'replace')); p += ln
        elif tag == 3: cp[idx] = ('int', struct.unpack_from('>i', d, p)[0]); p += 4
        elif tag == 4: cp[idx] = ('float', struct.unpack_from('>f', d, p)[0]); p += 4
        elif tag == 5: cp[idx] = ('long', struct.unpack_from('>q', d, p)[0]); p += 8; idx += 1
        elif tag == 6: cp[idx] = ('double', struct.unpack_from('>d', d, p)[0]); p += 8; idx += 1
        elif tag in (7, 8, 16, 19, 20): cp[idx] = ('ref', struct.unpack_from('>H', d, p)[0]); p += 2
        elif tag in (9, 10, 11, 12, 17, 18):
            cp[idx] = ('pair', struct.unpack_from('>H', d, p)[0], struct.unpack_from('>H', d, p+2)[0]); p += 4
        elif tag == 15: cp[idx] = ('mh', struct.unpack_from('>H', d, p)[0]); p += 3
        else: raise ValueError(f'tag cp tak dikenal {tag} di {p}')
        idx += 1
    return d, cp, p

def utf(cp, n):
    v = cp.get(n)
    return v[1] if v and v[0] == 'utf8' else f'#{n}'

def resolve(cp, n):
    v = cp.get(n)
    if not v: return f'#{n}'
    t = v[0]
    if t == 'utf8': return v[1]
    if t == 'ref': return utf(cp, v[1])
    if t == 'pair':
        cls = resolve(cp, v[1]) if cp.get(v[1],('',))[0]=='ref' else utf(cp, v[1])
        return f'{cls}.{utf(cp,v[2])}'
    if t == 'int': return str(v[1])
    if t == 'mh': return f'mh#{v[1]}'
    return f'{t}:{v[1]}'

def skip_member(d, p, cp, want_code=False):
    """p menunjuk awal access_flags. kembalikan (p_baru, code_bytes|None)."""
    p += 6  # acc, name, desc
    na = struct.unpack_from('>H', d, p)[0]; p += 2
    code = None
    for _ in range(na):
        an = struct.unpack_from('>H', d, p)[0]
        ln = struct.unpack_from('>I', d, p+2)[0]
        body = p + 6
        if want_code and utf(cp, an) == 'Code':
            # Code attribute: max_stack(u2) max_locals(u2) code_len(u4) code exception_table attrs
            # Code: max_stack(u2) max_locals(u2) code_len(u4) code
            clen = struct.unpack_from('>I', d, body+4)[0]
            code = d[body+8:body+8+clen]
        p = body + ln
    return p, code

def members(d, p, cp, want_code=False):
    n = struct.unpack_from('>H', d, p)[0]; p += 2
    out = []
    for _ in range(n):
        acc = struct.unpack_from('>H', d, p)[0]
        ni = struct.unpack_from('>H', d, p+2)[0]
        di = struct.unpack_from('>H', d, p+4)[0]
        p, code = skip_member(d, p, cp, want_code)
        out.append((acc, utf(cp, ni), utf(cp, di), code))
    return out, p

def load(path):
    d, cp, p = parse(path)
    p += 6                                     # access, this, super
    nic = struct.unpack_from('>H', d, p)[0]; p += 2 + 2*nic
    fields, p = members(d, p, cp)
    methods, p = members(d, p, cp, want_code=True)
    assert p <= len(d), f'offset melampaui file: {p} > {len(d)}'
    return d, cp, fields, methods, p

OPS = {}
def op(code, name, spec=''): OPS[code] = (name, spec)
op(0x00,'nop');op(0x01,'aconst_null')
for c,n in [(0x02,'iconst_m1'),(0x03,'iconst_0'),(0x04,'iconst_1'),(0x05,'iconst_2'),(0x06,'iconst_3'),(0x07,'iconst_4'),(0x08,'iconst_5'),
            (0x09,'lconst_0'),(0x0a,'lconst_1'),(0x0b,'fconst_0'),(0x0c,'fconst_1'),(0x0d,'fconst_2'),(0x0e,'dconst_0'),(0x0f,'dconst_1')]:
    op(c,n)
op(0x10,'bipush','b');op(0x11,'sipush','h');op(0x12,'ldc','u');op(0x13,'ldc_w','I');op(0x14,'ldc2_w','I')
for c,n in [(0x15,'iload'),(0x16,'lload'),(0x17,'fload'),(0x18,'dload'),(0x19,'aload')]: op(c,n,'u')
for k in range(4):
    op(0x1a+k,'iload_%d'%k);op(0x1e+k,'lload_%d'%k);op(0x22+k,'fload_%d'%k);op(0x26+k,'dload_%d'%k);op(0x2a+k,'aload_%d'%k)
for c,n in [(0x2e,'iaload'),(0x2f,'laload'),(0x30,'faload'),(0x31,'daload'),(0x32,'aaload'),(0x33,'baload'),(0x34,'caload'),(0x35,'saload')]: op(c,n)
for c,n in [(0x36,'istore'),(0x37,'lstore'),(0x38,'fstore'),(0x39,'dstore'),(0x3a,'astore')]: op(c,n,'u')
for k in range(4):
    op(0x3b+k,'istore_%d'%k);op(0x3f+k,'lstore_%d'%k);op(0x43+k,'fstore_%d'%k);op(0x47+k,'dstore_%d'%k);op(0x4b+k,'astore_%d'%k)
for c,n in [(0x4f,'iastore'),(0x50,'lastore'),(0x51,'fastore'),(0x52,'dastore'),(0x53,'aastore'),(0x54,'bastore'),(0x55,'castore'),(0x56,'sastore'),
            (0x57,'pop'),(0x58,'pop2'),(0x59,'dup'),(0x5a,'dup_x1'),(0x5b,'dup_x2'),(0x5c,'dup2'),(0x5d,'dup2_x1'),(0x5e,'dup2_x2'),(0x5f,'swap'),
            (0x60,'iadd'),(0x61,'ladd'),(0x62,'fadd'),(0x63,'dadd'),(0x64,'isub'),(0x65,'lsub'),(0x66,'fsub'),(0x67,'dsub'),
            (0x68,'imul'),(0x69,'lmul'),(0x6a,'fmul'),(0x6b,'dmul'),(0x6c,'idiv'),(0x6d,'ldiv'),(0x6e,'fdiv'),(0x6f,'ddiv'),
            (0x70,'irem'),(0x71,'lrem'),(0x72,'frem'),(0x73,'drem'),(0x74,'ineg'),(0x75,'lneg'),(0x76,'fneg'),(0x77,'dneg'),
            (0x78,'ishl'),(0x79,'lshl'),(0x7a,'ishr'),(0x7b,'lshr'),(0x7c,'iushr'),(0x7d,'lushr'),(0x7e,'iand'),(0x7f,'land'),
            (0x80,'ior'),(0x81,'lor'),(0x82,'ixor'),(0x83,'lxor')]: op(c,n)
op(0x84,'iinc','i2i')
for c,n in [(0x85,'i2l'),(0x86,'i2f'),(0x87,'i2d'),(0x88,'l2i'),(0x89,'l2f'),(0x8a,'l2d'),(0x8b,'f2i'),(0x8c,'f2l'),(0x8d,'f2d'),
            (0x8e,'d2i'),(0x8f,'d2l'),(0x90,'d2f'),(0x91,'i2b'),(0x92,'i2c'),(0x93,'i2s'),(0x94,'lcmp'),(0x95,'fcmpl'),(0x96,'fcmpg'),
            (0x97,'dcmpl'),(0x98,'dcmpg')]: op(c,n)
for c,n in [(0x99,'ifeq'),(0x9a,'ifne'),(0x9b,'iflt'),(0x9c,'ifge'),(0x9d,'ifgt'),(0x9e,'ifle'),
            (0x9f,'if_icmpeq'),(0xa0,'if_icmpne'),(0xa1,'if_icmplt'),(0xa2,'if_icmpge'),(0xa3,'if_icmpgt'),(0xa4,'if_icmple'),
            (0xa5,'if_acmpeq'),(0xa6,'if_acmpne'),(0xa7,'goto'),(0xa8,'jsr'),(0xc6,'ifnull'),(0xc7,'ifnonnull')]: op(c,n,'j')
op(0xa9,'ret','u')
for c,n in [(0xac,'ireturn'),(0xad,'lreturn'),(0xae,'freturn'),(0xaf,'dreturn'),(0xb0,'areturn'),(0xb1,'return'),
            (0xbe,'arraylength'),(0xbf,'athrow'),(0xc2,'monitorenter'),(0xc3,'monitorexit')]: op(c,n)
for c,n in [(0xb2,'getstatic'),(0xb3,'putstatic'),(0xb4,'getfield'),(0xb5,'putfield'),(0xb6,'invokevirtual'),(0xb7,'invokespecial'),
            (0xb8,'invokestatic'),(0xbb,'new'),(0xbd,'anewarray'),(0xc0,'checkcast'),(0xc1,'instanceof')]: op(c,n,'I')
op(0xb9,'invokeinterface','Iu');op(0xba,'invokedynamic','I');op(0xbc,'newarray','u')
op(0xc4,'wide','wide');op(0xc5,'multianewarray','Iu');op(0xc8,'goto_w','J4');op(0xc9,'jsr_w','J4')
op(0xaa,'tableswitch','ts');op(0xab,'lookupswitch','ls')

def disasm(code, cp):
    lines = []; i = 0; n = len(code)
    while i < n:
        start = i; opc = code[i]; i += 1
        name, spec = OPS.get(opc, ('???_%02x' % opc, ''))
        arg = ''
        if spec == 'b': arg = str(struct.unpack_from('>b', code, i)[0]); i += 1
        elif spec == 'u': arg = str(code[i]); i += 1
        elif spec == 'h': arg = str(struct.unpack_from('>h', code, i)[0]); i += 2
        elif spec == 'I':
            ix = struct.unpack_from('>H', code, i)[0]; i += 2; arg = resolve(cp, ix)
        elif spec == 'Iu':
            ix = struct.unpack_from('>H', code, i)[0]; i += 4; arg = resolve(cp, ix)
        elif spec == 'j':
            off = struct.unpack_from('>h', code, i)[0]; i += 2; arg = str(start + off)
        elif spec == 'J4':
            off = struct.unpack_from('>i', code, i)[0]; i += 4; arg = str(start + off)
        elif spec == 'i2i':
            a = code[i]; b = struct.unpack_from('>b', code, i+1)[0]; i += 2; arg = f'{a}, {b}'
        elif spec == 'ts':
            while i % 4: i += 1
            df = struct.unpack_from('>i', code, i)[0]; i += 4
            lo = struct.unpack_from('>i', code, i)[0]; i += 4
            hi = struct.unpack_from('>i', code, i)[0]; i += 4
            t = [struct.unpack_from('>i', code, i+4*k)[0] for k in range(hi-lo+1)]; i += 4*(hi-lo+1)
            arg = f'default->{start+df} ' + ' '.join(f'{lo+k}->{start+x}' for k,x in enumerate(t))
        elif spec == 'ls':
            while i % 4: i += 1
            df = struct.unpack_from('>i', code, i)[0]; i += 4
            npair = struct.unpack_from('>i', code, i)[0]; i += 4
            ps = []
            for _ in range(npair):
                k = struct.unpack_from('>i', code, i)[0]; x = struct.unpack_from('>i', code, i+4)[0]; i += 8
                ps.append(f'{k}->{start+x}')
            arg = f'default->{start+df} ' + ' '.join(ps)
        elif spec == 'wide':
            o2 = code[i]; i += 1
            if o2 == 0x84:
                ix = struct.unpack_from('>H', code, i)[0]; c2 = struct.unpack_from('>h', code, i+2)[0]; i += 4
                name, arg = 'wide/iinc', f'{ix}, {c2}'
            else:
                ix = struct.unpack_from('>H', code, i)[0]; i += 2
                name = 'wide/' + OPS.get(o2, ('?',))[0]; arg = str(ix)
        lines.append((start, name, arg))
    return lines


def mref(cp, ix):
    v = cp.get(ix)
    if not v or v[0] != 'pair': return f'#{ix}'
    owner = cp.get(v[1])
    owner = utf(cp, owner[1]) if owner and owner[0]=='ref' else f'#{v[1]}'
    nat = cp.get(v[2])
    if not nat or nat[0] != 'pair': return f'{owner}.#{v[2]}'
    return f'{owner}.{utf(cp,nat[1])}{utf(cp,nat[2])}'

def const(cp, ix):
    v = cp.get(ix)
    if not v: return f'#{ix}'
    if v[0] in ('utf8','int','float','long','double'): return repr(v[1])
    return resolve(cp, ix)
