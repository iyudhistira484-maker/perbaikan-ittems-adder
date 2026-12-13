import sys, struct
sys.path.insert(0,'tools')
import jdis

def walk(code, cp, start=None, end=None):
    i=0; n=len(code); out=[]
    while i<n:
        st=i; opc=code[i]; i+=1
        name,spec = jdis.OPS.get(opc,('?%02x'%opc,''))
        arg=''
        if opc==0x12: ix=code[i]; i+=1; arg=f'# {jdis.const(cp,ix)}'
        elif opc==0x13: ix=struct.unpack_from('>H',code,i)[0]; i+=2; arg=f'# {jdis.const(cp,ix)}'
        elif opc==0x14: ix=struct.unpack_from('>H',code,i)[0]; i+=2; arg=f'# {jdis.const(cp,ix)}'
        elif spec=='b': arg=str(struct.unpack_from('>b',code,i)[0]); i+=1
        elif spec=='u': arg=str(code[i]); i+=1
        elif spec=='h': arg=str(struct.unpack_from('>h',code,i)[0]); i+=2
        elif spec=='I':
            ix=struct.unpack_from('>H',code,i)[0]; i+=2
            arg = jdis.mref(cp,ix) if opc>=0xb2 else jdis.resolve(cp,ix)
        elif spec=='Iu': ix=struct.unpack_from('>H',code,i)[0]; i+=4; arg=jdis.mref(cp,ix)
        elif spec=='j': off=struct.unpack_from('>h',code,i)[0]; i+=2; arg=f'->{st+off}'
        elif spec=='J4': off=struct.unpack_from('>i',code,i)[0]; i+=4; arg=f'->{st+off}'
        elif spec=='i2i': arg=f'{code[i]},{struct.unpack_from(">b",code,i+1)[0]}'; i+=2
        elif spec=='wide':
            o2=code[i]; i+=1
            if o2==0x84:
                ix=struct.unpack_from('>H',code,i)[0]; c2=struct.unpack_from('>h',code,i+2)[0]; i+=4; name='wide/iinc'; arg=f'{ix},{c2}'
            else:
                ix=struct.unpack_from('>H',code,i)[0]; i+=2; name='wide'; arg=str(ix)
        elif spec=='ts':
            while i%4: i+=1
            df=struct.unpack_from('>i',code,i)[0]; lo=struct.unpack_from('>i',code,i+4)[0]; hi=struct.unpack_from('>i',code,i+8)[0]
            i+=12+4*(hi-lo+1); arg=f'default->{st+df}'
        elif spec=='ls':
            while i%4: i+=1
            df=struct.unpack_from('>i',code,i)[0]; npr=struct.unpack_from('>i',code,i+4)[0]; i+=8+8*npr; arg=f'default->{st+df}'
        out.append((st,name,arg))
    return out

if __name__=='__main__':
    f=sys.argv[1]; mi=int(sys.argv[2]) if len(sys.argv)>2 else None
    a=int(sys.argv[3]) if len(sys.argv)>3 else None
    b=int(sys.argv[4]) if len(sys.argv)>4 else None
    d,cp,fields,methods,end = jdis.load(f)
    sel = methods if mi is None else [methods[mi]]
    for acc,name,desc,code in sel:
        if not code: continue
        print(f"\n===== {name}{desc} ({len(code)}B) =====")
        for st,nm,arg in walk(code,cp):
            if a is not None and not (a<=st<=b): continue
            print(f"{st:5d}  {nm:20s} {arg}")
