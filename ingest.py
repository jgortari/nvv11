import re, hashlib, io, zipfile
import fitz

def unpack(name, data):
    if data.startswith(b'%PDF'):
        yield name, data
    elif zipfile.is_zipfile(io.BytesIO(data)):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if len(z.infolist()) > 5000 or sum(x.file_size for x in z.infolist()) > 2_000_000_000:
                raise ValueError('Archive exceeds safety limits')
            for x in z.infolist():
                if not x.is_dir() and x.file_size <= 100_000_000:
                    with z.open(x) as f:
                        if f.read(4)==b'%PDF':
                            yield x.filename, z.read(x)
    else: raise ValueError('Not a PDF or ZIP')

def parse(name, data):
    with fitz.open(stream=data,filetype='pdf') as pdf:
        pages=[p.get_text(sort=True) for p in pdf]
    if not pages or sum(map(len,pages))<100: raise ValueError('No extractable text; OCR not supported')
    head=pages[0]
    committee=re.search(r'((?:ASSEMBLY|SENATE)\s+(?:JOINT\s+)?COMMITTEE\s+ON\s+[^\n]+)',head,re.I)
    date=re.search(r'\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}\b',head,re.I)
    mid=re.search(r'Minutes\s+ID:\s*(\d+)',head,re.I)
    bills=[]
    for p in pages:
        bills.append(sorted(set(re.sub(r'\s+',' ',m.group(0)).upper() for m in re.finditer(r'\b(?:Assembly Bill|Senate Bill|A\.?B\.?|S\.?B\.?)\s*\d+\b',p,re.I))))
    return dict(name=name,sha=hashlib.sha256(data).hexdigest(),committee=committee.group(1).title() if committee else 'Unknown',meeting_date=date.group(0) if date else 'Unknown',year=int(date.group(0)[-4:]) if date else None,minutes_id=mid.group(1) if mid else None,pages=pages,bills=bills)
