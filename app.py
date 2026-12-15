import streamlit as st
import hmac
from database import connect,init,save,search
from ingest import unpack,parse
st.set_page_config(page_title='Nevada Legislative Intelligence',page_icon='🏛️',layout='wide')
st.title('Nevada Legislative Intelligence')
st.caption('City of Reno | Historical research pilot · Version 1.1')
try:
    cfg=st.secrets
    staff=cfg['STAFF_PASSWORD']; admin=cfg['ADMIN_PASSWORD']; url=cfg['DATABASE_URL']
    if not staff or not admin or staff==admin: raise ValueError()
except Exception:
    st.error('Configure DATABASE_URL and distinct STAFF_PASSWORD and ADMIN_PASSWORD in Streamlit secrets.');st.stop()
if 'role' not in st.session_state:
    with st.form('login'):
        pw=st.text_input('Access password',type='password')
        if st.form_submit_button('Sign in'):
            if hmac.compare_digest(pw,admin): st.session_state.role='admin';st.rerun()
            elif hmac.compare_digest(pw,staff): st.session_state.role='staff';st.rerun()
            else: st.error('Invalid password')
    st.stop()
if st.sidebar.button('Sign out'):
    st.session_state.clear();st.rerun()
try:
    c=connect(url);init(c)
except Exception:
    st.error('Database connection or initialization failed. Check configuration and permissions.');st.stop()
try:
    stats=c.execute('SELECT count(*) AS n,coalesce(sum((SELECT count(*) FROM nli.pages p WHERE p.doc_id=d.id)),0) AS pages FROM nli.documents d').fetchone()
    st.caption(f"Archive: {stats['n']} documents · {stats['pages']} pages")
    mode=st.sidebar.radio('Navigation',['AI Research','Keyword Search','Manage documents'] if st.session_state.role=='admin' else ['AI Research','Keyword Search'])
    if mode=='Manage documents':
        st.header('Import historical minutes')
        uploads=st.file_uploader('PDFs or ZIP archives (including PDFs without extensions)',accept_multiple_files=True)
        if st.button('Import documents',disabled=not uploads):
            added=duplicates=failed=0
            for u in uploads:
                try:
                    for name,data in unpack(u.name,u.getvalue()):
                        try:
                            d=parse(name,data)
                            if save(c,d,data): added+=1
                            else: duplicates+=1
                        except Exception as e: failed+=1;st.warning(f'{name}: {type(e).__name__}')
                except Exception as e: failed+=1;st.warning(f'{u.name}: {type(e).__name__}')
            st.success(f'Imported {added}; duplicates {duplicates}; failed {failed}.')
        st.dataframe(c.execute('SELECT name,committee,meeting_date,year,minutes_id FROM nli.documents ORDER BY id DESC').fetchall(),use_container_width=True)
    elif mode=='AI Research':
        from openai import OpenAI
        from research import run,SECTIONS
        from reports import make_report
        st.header('What would you like to research?')
        st.caption('Search official historical minutes using a plain-language question.')
        years=[r['year'] for r in c.execute('SELECT DISTINCT year FROM nli.documents WHERE year IS NOT NULL ORDER BY year DESC').fetchall()]
        with st.form('ai_research'):
            question=st.text_area('Research question',placeholder='What concerns have lawmakers raised about public works requirements?',max_chars=2000)
            depth=st.radio('Research depth',['Quick Answer','Research Brief','Deep Research'],index=1,horizontal=True)
            year=st.selectbox('Meeting year',['All']+years)
            generate=st.form_submit_button('Generate research')
        if generate:
            st.session_state.pop('ai_result',None)
            if not question.strip(): st.warning('Enter a research question.')
            elif not cfg.get('OPENAI_API_KEY'): st.error('Administrator must configure OPENAI_API_KEY in secrets.')
            else:
                try:
                    with st.spinner('Finding historical evidence and preparing research...'):
                        client=OpenAI(api_key=cfg['OPENAI_API_KEY'],timeout=120,max_retries=1)
                        findings,evidence,queries=run(c,client,cfg.get('OPENAI_MODEL','gpt-4.1-mini'),question,None if year=='All' else year,depth)
                        coverage=f"Archive at time of research: {stats['n']} documents, {stats['pages']} pages; year filter: {year}; retrieved {len(evidence)} pages. Retrieval is selective, not exhaustive."
                        st.session_state.ai_result=(question,depth,findings,evidence,queries,coverage)
                except Exception as e: st.error(f'Research failed ({type(e).__name__}). Check API key, model access, billing and connectivity.')
        if 'ai_result' in st.session_state:
            question,depth,findings,evidence,queries,coverage=st.session_state.ai_result
            st.subheader(question);st.caption(coverage)
            st.info('AI-assisted draft. Citation IDs and exact quotation text are checked automatically; staff must verify interpretation and attribution. Not an official fiscal note.')
            if not findings: st.warning('No usable grounded findings. Try a narrower question or import more relevant minutes.')
            else:
                for section in SECTIONS:
                    items=[f for f in findings if f['section']==section]
                    if items:
                        st.subheader(section)
                        for f in items:
                            st.write(f"**{f['kind']}** — {f['text']} " + ' '.join('['+x+']' for x in f['sources']))
                            if f['quote']: st.text('“'+f['quote']+'” — '+f['speaker'])
                st.download_button('Download Word briefing',make_report(question,depth,findings,evidence,coverage),'legislative-briefing.docx',mime='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
            st.subheader('Historical evidence')
            for key,r in evidence.items():
                with st.expander(f"[{key}] {r['committee']} | {r['meeting_date']} | PDF p. {r['page']}"):
                    st.text(r['body'])
                    if st.button('Prepare original PDF',key='ai_prep_'+key): st.session_state['ai_pdf_'+key]=r['id']
                    if st.session_state.get('ai_pdf_'+key)==r['id']:
                        data=c.execute('SELECT pdf FROM nli.documents WHERE id=%s',(r['id'],)).fetchone()
                        if data: st.download_button('Download original minutes',bytes(data['pdf']),r['name'] if r['name'].lower().endswith('.pdf') else r['name']+'.pdf',key='ai_dl_'+key)
            with st.expander('Search methodology'): st.write(queries)
    else:
        st.header('Research historical discussions')
        st.write('Search a topic, bill number, statute or speaker. Use quotes for exact phrases, OR for alternatives.')
        years=[r['year'] for r in c.execute('SELECT DISTINCT year FROM nli.documents WHERE year IS NOT NULL ORDER BY year DESC').fetchall()]
        with st.form('search'):
            q=st.text_input('Search',placeholder='"public works" OR apprenticeship')
            year=st.selectbox('Meeting year',['All']+years)
            go=st.form_submit_button('Search')
        if go: st.session_state.query=(q,year)
        if st.session_state.get('query'):
            q,year=st.session_state.query
            if q.strip():
                rows=search(c,q,None if year=='All' else year)
                st.write(f'{len(rows)} matching pages (maximum 50)')
                for i,r in enumerate(rows):
                    with st.expander(f"{r['committee']} | {r['meeting_date']} | PDF p. {r['page']}"):
                        st.caption(r['name']);st.text(r['body'])
                        if r['bills']:st.caption('Bill references on page: '+', '.join(r['bills']))
                        if st.button('Prepare original PDF',key=f'prep{i}'):
                            st.session_state[f'pdf{i}']=r['id']
                        if st.session_state.get(f'pdf{i}')==r['id']:
                            data=c.execute('SELECT pdf FROM nli.documents WHERE id=%s',(r['id'],)).fetchone()['pdf']
                            st.download_button('Download original minutes',bytes(data),r['name'] if r['name'].lower().endswith('.pdf') else r['name']+'.pdf',key=f'dl{i}')
        st.caption('Keyword search mode. For AI analysis and Word export, select AI Research.')
finally: c.close()
