import psycopg
from psycopg.rows import dict_row

def connect(url): return psycopg.connect(url,row_factory=dict_row,autocommit=True)

def init(c):
    with c.transaction():
        c.execute('CREATE SCHEMA IF NOT EXISTS nli')
        c.execute('''CREATE TABLE IF NOT EXISTS nli.documents(id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, sha text UNIQUE NOT NULL, name text NOT NULL, committee text, meeting_date text, year integer, minutes_id text, pdf bytea NOT NULL)''')
        c.execute('''CREATE TABLE IF NOT EXISTS nli.pages(doc_id bigint REFERENCES nli.documents(id) ON DELETE CASCADE, page integer, body text NOT NULL, bills text[], search tsvector GENERATED ALWAYS AS (to_tsvector('english',body)) STORED, PRIMARY KEY(doc_id,page))''')
        c.execute('CREATE INDEX IF NOT EXISTS nli_pages_search ON nli.pages USING gin(search)')

def save(c,d,data):
    with c.transaction():
        row=c.execute('INSERT INTO nli.documents(sha,name,committee,meeting_date,year,minutes_id,pdf) VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(sha) DO NOTHING RETURNING id',(d['sha'],d['name'],d['committee'],d['meeting_date'],d['year'],d['minutes_id'],data)).fetchone()
        if not row:return False
        with c.cursor() as cur: cur.executemany('INSERT INTO nli.pages(doc_id,page,body,bills) VALUES (%s,%s,%s,%s)',[(row['id'],i+1,p,d['bills'][i]) for i,p in enumerate(d['pages'])])
        return True

def search(c,q,year=None):
    return c.execute('''SELECT d.id,d.name,d.committee,d.meeting_date,d.year,p.page,p.body,p.bills,ts_rank(p.search,websearch_to_tsquery('english',%s)) AS rank FROM nli.pages p JOIN nli.documents d ON d.id=p.doc_id WHERE p.search @@ websearch_to_tsquery('english',%s) AND (%s::integer IS NULL OR d.year=%s) ORDER BY rank DESC,d.id,p.page LIMIT 50''',(q,q,year,year)).fetchall()
