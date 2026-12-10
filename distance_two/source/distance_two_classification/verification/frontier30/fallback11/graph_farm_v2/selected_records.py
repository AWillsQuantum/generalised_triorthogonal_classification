"""Validate framing/all ordinals and replay only positive exceptional records.

The full payload SHA and frozen independent range receipt are checked by the
caller. Complete bounded tensor/basis verification remains the responsibility
of the unchanged original collector and final sector gate. Nothing is excluded
from that scientific census here.
"""
from array import array
import struct,sys

def selected(path,expected,stats,codec):
    n,k,first,count=expected;body=path.read_bytes()
    assert codec.HEADER.unpack_from(body)==(b'D2UNO11\0',n,k,first,count,1,80,bytes(24))
    assert len(body)==64+80*count
    blocks=array('Q');blocks.frombytes(body[64:]);assert blocks.itemsize==8
    if sys.byteorder=='little':blocks.byteswap()
    assert blocks[::10]==array('Q',range(first,first+count))
    status=body[72::80];dimensions=body[73::80]
    assert len(status)==len(dimensions)==count
    assert all((s==0 and 0<=q<k)or(s in(1,2)and q==k)for s,q in zip(status,dimensions))
    assert status.count(0)==stats['zero']+stats['intrinsic_less_than_physical']and status.count(1)==stats['bounded']and status.count(2)==stats['unsupported']
    result=[]
    for offset,s in enumerate(status):
        if s!=2:continue
        values=codec.RECORD.unpack_from(body,64+80*offset);ordinal,code,q,initial,points,colors,rounds,reserved=values[:8];key=list(values[8:12]);basis=list(values[12:23]);padding=values[23]
        assert(ordinal,code,q)==(first+offset,2,k)and reserved==0 and not any(padding)
        assert k<=initial<1<<k and 1024<points<1<<k and 1<=colors<1<<k and 0<=rounds<=3 and not any(key+basis)
        result.append(dict(index=ordinal,status=2,intrinsic=q,initial_points=initial,primal_points=points,colors=colors,refinements=rounds,words=key,basis=basis))
    return result
