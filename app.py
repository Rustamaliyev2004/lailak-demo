
from pathlib import Path
from io import BytesIO
from datetime import date
import copy,html,json,re,tempfile,hashlib,sys,zipfile
import streamlit as st
import pandas as pd
import pymupdf as fitz
from engine import extract,review,parse_text,next_project
from project_checks import STATUSES,PASSED,QUESTION,NOT_CHECKED,BUDGET_FIELDS,EARLIER_FIELDS,MATERIAL_FIELDS,RATING_FIELDS,as_date,clean_project,money
import contractor,evidence,letter,materials
from texts import LANGUAGES,T,translate
ROOT=Path(__file__).parent
PACKETS={'Full review: request with problems':'full_issues','Full review: prices, quantities and changed files':'full_files','Full review: clean request':'full_clean','Full review: contractor’s rating fell':'full_contractor','Clean request':'clean','Request with repeated support':'issues'}
PACKET_NOTES={'full_issues':'Invented records. The same invoice appears in Latin and in Cyrillic, one invoice is numbered twice, the site is stopped and the budget has three problems.','full_files':'Invented records. Every total matches. The problems are in the invoice lines, inside one PDF file, in the expert review and in the site photo.','full_clean':'Invented records. The project is active and every check should pass.','full_contractor':'Invented records. The documents are the same as in the clean request and every total matches. Only the contractor’s rating changed this month.'}
TITLES={'possible_repeat':'Possible repeat','tax_id_conflict':'Two tax IDs for one invoice','tax_id_name_mismatch':'One tax ID, two company names','tax_id_invalid':'Tax ID looks wrong','buyer_mismatch':'Another company is the buyer','project_not_active':'Site is not active','contractor_mismatch':'Different contractor','deadline_passed':'Deadline has passed','line_overdrawn':'Budget line is over its limit','ahead_of_progress':'Payment is ahead of the work','rows_total_mismatch':'Budget lines do not match the request','earlier_total_changed':'Earlier payments do not match','funds_short':'Not enough money left to finish','behind_schedule':'Work is behind schedule','project_file_mismatch':'Project file is for another project','rating_below_minimum':'Rating is below the bank’s minimum','rating_fell':'Contractor’s rating fell','contractor_not_rated':'Contractor has no state rating','contractor_bad_faith':'Contractor is on the bad-faith register','line_arithmetic':'Invoice line does not add up','price_above_exchange':'Price is above the state exchange','price_above_estimate':'Price is above the estimate','quantity_above_estimate':'More material than the estimate','file_changed':'File was changed after saving','photo_repeated':'Photo was used before','photo_old':'Photo is old','photo_far':'Photo was taken elsewhere','review_negative':'Expert review is negative','review_expired':'Expert review has expired','review_other_client':'Expert review is for another client','budget_above_review':'Budget is above the approved cost'}
LANG=st.session_state.get('lang') or ('en' if st.query_params.get('lang')=='en' else 'uz')
def _(text,**params):return translate(T(text,**params) if params else text,LANG)
def choice(widget,label,options,name,start,**more):
 """A choice with translated options. The browser keeps the old words when the language changes, so each language has its own widget and the chosen value is carried over."""
 kept=st.session_state.setdefault('kept',{});key=name+'_'+LANG
 if key not in st.session_state:st.session_state[key]=kept.get(name,start)
 kept[name]=widget(label,options,key=key,**more)
 return kept[name]
def title(finding):return _(TITLES.get(finding['code'],finding['code'].replace('_',' ').capitalize()))
def field_label(key):
 if LANG=='en':return key
 for ending in ('_requires_review','_ambiguous','_unverified','_invalid'):
  if key.endswith(ending):return _(key[:-len(ending)])+': '+_(ending)
 return _(key)
def cite(source):return _(source['file'])+(' / '+_('page {n}',n=source['page']) if source.get('page') else ' / '+_(source.get('where','')))
def table_rows(frame):
 plain=lambda v:None if pd.isna(v) else int(v) if isinstance(v,float) and v.is_integer() else v
 return [r for r in ({k:plain(v) for k,v in row.items()} for row in frame.to_dict('records')) if any(v not in (None,'') for v in r.values())]
def register_form(saved,key,tin):
 """State registers: one lookup when the officer presses the button, or values typed in by hand."""
 st.markdown('**'+_('Contractor in state registers')+'**')
 st.caption(_('The button sends only this STIR to the ministry’s public site. You can also open the pages and type in what they show. Look the contractor up again before every payment.'))
 found=st.session_state.get(key+'found')
 a,b,c=st.columns(3)
 if a.button(_('Look up this STIR now'),key=key+'lookup',disabled=not tin.strip()):
  try:
   with st.spinner(_('Asking the state registers. This can take up to 30 seconds. Do not change anything until it finishes.')):found,unread=contractor.look_up(tin)
   st.session_state[key+'found']=found
   if unread:st.warning(_('These registers did not answer: {parts}. Open the page and type in what it shows.',parts=unread))
  except ValueError as e:st.error(_(e.args[0]))
 b.link_button(_('Open the rating page'),contractor.RATING_PAGE);c.link_button(_('Open the bad-faith register'),contractor.BAD_FAITH_PAGE)
 # A new lookup gets new widgets, so the old values cannot stay on the screen.
 if found:saved={**saved,**found};key+='found_'+hashlib.sha256(json.dumps(found).encode()).hexdigest()[:8]+'_'
 seen=saved.get('registers') or {};blank='Not entered'
 def pick(where,label,name,options):
  value=choice(where.selectbox,_(label),[blank,*options],key+name,seen.get(name) if seen.get(name) in options else blank,format_func=_)
  return None if value==blank else value
 a,b,c=st.columns(3)
 asked=a.text_input(_('STIR that was looked up'),seen.get('tin') or '',placeholder=tin.strip(),key=key+'reg_tin')
 name=b.text_input(_('Company name in the registers'),seen.get('name') or '',key=key+'reg_name')
 viewed=c.date_input(_('Date the registers were viewed'),value=as_date(seen.get('viewed_on')),format='DD.MM.YYYY',key=key+'viewed')
 a,b,c=st.columns(3)
 rated=pick(a,'Is there a rating?','rated',['Yes','No'])
 listed=pick(b,'On the bad-faith register?','bad_faith',['Yes','No'])
 end=c.date_input(_('Listed until'),value=as_date(seen.get('bad_faith_to')),format='DD.MM.YYYY',key=key+'listed_to') if listed=='Yes' else None
 frame=pd.DataFrame(saved.get('ratings') or [],columns=list(RATING_FIELDS))
 frame['date']=pd.to_datetime(frame['date'],errors='coerce');frame['score']=pd.to_numeric(frame['score'],errors='coerce').astype(float);frame['rating']=frame['rating'].astype('string')
 rows=table_rows(st.data_editor(frame.sort_values('date',ascending=False,ignore_index=True),num_rows='dynamic',hide_index=True,width='stretch',key=key+'ratings',column_config={'date':st.column_config.DateColumn(_('Rating date'),format='DD.MM.YYYY'),'rating':st.column_config.SelectboxColumn(_('Rating'),options=list(contractor.RATINGS)),'score':st.column_config.NumberColumn(_('Score'),format='%.1f')}))
 iso=lambda d:d.isoformat()[:10] if d is not None else None
 return {'tin':asked.strip() or tin.strip(),'name':name.strip(),'viewed_on':iso(viewed),'category':seen.get('category'),'rated':rated,'bad_faith':listed,'bad_faith_from':seen.get('bad_faith_from') if listed=='Yes' else None,'bad_faith_to':iso(end)},[{**r,'date':iso(r.get('date'))} for r in rows]
def project_form(saved,key):
 """Show the bank's project file as an editable form and return its current values."""
 record=saved.get('record') or {}
 def day(where,label,value,name):return where.date_input(_(label),value=as_date(value),format='DD.MM.YYYY',key=key+name)
 def amount(where,label,name):
  value=saved.get(name)
  entered=where.number_input(_(label),value=float(value) if isinstance(value,(int,float)) else None,min_value=0.0,step=1_000_000.0,format='%.0f',key=key+name)
  where.caption(money(str(entered),'') if entered is not None else _('Not entered'))
  return entered
 def grid(name,fields,numbers,config):
  frame=pd.DataFrame(saved.get(name) or [],columns=list(fields))
  for f in fields:frame[f]=pd.to_numeric(frame[f],errors='coerce').astype(float) if f in numbers else frame[f].astype(object).where(frame[f].notna(),None).map(lambda v:None if v is None else str(v)).astype('string')
  return table_rows(st.data_editor(frame,num_rows='dynamic',hide_index=True,width='stretch',column_config=config,key=key+name))
 money_column=lambda label:st.column_config.NumberColumn(_(label),min_value=0,format='localized')
 text=lambda label:st.column_config.TextColumn(_(label))
 with st.expander(_('Bank project file: status, contractor, budget and earlier invoices')):
  st.caption(_('Look the project up on the ministry’s public map and type in what it shows. The app does not collect it. Empty fields are reported as “Could not check”.'))
  a,b,c=st.columns(3)
  options=['Not entered',*STATUSES]
  status=choice(a.selectbox,_('Site status on the public map'),options,key+'status',record['status'] if record.get('status') in STATUSES else options[0],format_func=lambda s:_(s) if LANG=='uz' or s not in STATUSES else f'{s} ({STATUSES[s]})')
  checked=day(b,'Date the map was viewed',record.get('checked_on'),'checked')
  reviewed=day(c,'Review date',saved.get('review_date') or date.today(),'reviewed')
  a,b,c=st.columns(3)
  contractor_name=a.text_input(_('Contractor on the map'),record.get('contractor') or '',key=key+'contractor')
  contractor_tin=b.text_input(_('Contractor STIR'),record.get('contractor_tin') or '',key=key+'contractor_tin')
  project_id=c.text_input(_('Project ID'),saved.get('project_id') or '',key=key+'project_id')
  a,b,c=st.columns(3)
  start=day(a,'Construction start',saved.get('start_date'),'start');deadline=day(b,'Deadline on the map',record.get('deadline'),'deadline')
  currency=c.text_input(_('Budget currency'),saved.get('currency') or 'UZS',key=key+'currency')
  minimum=choice(st.selectbox,_('Bank’s minimum rating for contractors'),['Not entered',*contractor.RATINGS],key+'min_rating',saved.get('min_rating') if saved.get('min_rating') in contractor.RATINGS else 'Not entered',format_func=_)
  registers,ratings=register_form(saved,key,contractor_tin)
  st.markdown('**'+_('Budget lines')+'**')
  budget=grid('budget',BUDGET_FIELDS,('budget','paid','request','inspected'),{'line':text('Budget line'),'budget':money_column('Budget'),'paid':money_column('Paid earlier'),'request':money_column('In this request'),'inspected':st.column_config.NumberColumn(_('Work inspected, %'),min_value=0,max_value=100)})
  a,b,c=st.columns(3)
  st.markdown('**'+_('Materials in the approved estimate')+'**')
  st.caption(_('Prices are per unit without VAT. The app compares them with the invoices, and compares the invoices with deals on the state exchange.'))
  estimate=grid('materials',MATERIAL_FIELDS,('needed','used_before','price'),{'material':text('Material'),'unit':text('Unit'),'needed':money_column('Quantity in the estimate'),'used_before':money_column('Bought earlier'),'price':money_column('Price in the estimate')})
  a,b,c=st.columns(3)
  latitude=a.number_input(_('Site latitude'),value=float(saved['site_latitude']) if isinstance(saved.get('site_latitude'),(int,float)) else None,min_value=-90.0,max_value=90.0,format='%.5f',key=key+'latitude')
  longitude=b.number_input(_('Site longitude'),value=float(saved['site_longitude']) if isinstance(saved.get('site_longitude'),(int,float)) else None,min_value=-180.0,max_value=180.0,format='%.5f',key=key+'longitude')
  c.metric(_('Earlier site photos on file'),len(saved.get('earlier_photos') or []))
  a,b,c=st.columns(3)
  loan=amount(a,'Loan left before this payment','loan_left');own=amount(b,'Developer’s own money left','own_funds_left');finish=amount(c,'Estimated cost to finish after this payment','cost_to_finish')
  st.markdown('**'+_('Invoices from earlier requests and other projects')+'**')
  earlier=grid('earlier_invoices',EARLIER_FIELDS,('amount',),{'where':text('Project and request'),'supplier':text('Supplier'),'tin':text('Supplier STIR'),'number':text('Invoice number'),'amount':money_column('Amount'),'currency':text('Currency'),'date':text('Date')})
  iso=lambda d:d.isoformat() if d else None
  whole=lambda v:int(v) if v is not None and float(v).is_integer() else v
  current={'project_id':project_id.strip(),'currency':currency.strip(),'review_date':iso(reviewed),'start_date':iso(start),'record':{'status':status if status in STATUSES else None,'checked_on':iso(checked),'contractor':contractor_name.strip(),'contractor_tin':contractor_tin.strip(),'deadline':iso(deadline)},'loan_left':whole(loan),'own_funds_left':whole(own),'cost_to_finish':whole(finish),'min_rating':minimum if minimum in contractor.RATINGS else None,'registers':registers,'ratings':ratings,'budget':budget,'earlier_invoices':earlier,'materials':estimate,'site_latitude':latitude,'site_longitude':longitude,'earlier_photos':saved.get('earlier_photos') or []}
  st.download_button(_('Save this project file (JSON)'),json.dumps(current,ensure_ascii=False,indent=2),'lailak_project_file.json','application/json',key=key+'save')
 return current
st.set_page_config(page_title=_('Lailak | Construction finance review'),page_icon='🕊',layout='wide')
st.markdown("""<style>
.block-container{padding-top:4rem;max-width:1450px}
h1,h2,h3{letter-spacing:-.7px}h1{font-size:2.55rem!important}
[data-testid="stSidebar"]{background:#102c34}
[data-testid="stSidebar"] *{color:#edf5f0}
[data-testid="stMetric"]{background:#f0f6f2;border:1px solid #deebe1;border-radius:12px;padding:17px}
.stButton>button[kind="primary"]{background:#126b57;border:none}
</style>""",unsafe_allow_html=True)
with st.sidebar:
 st.image(str(ROOT/'assets/logo_dark.png'),width=175)
 st.caption(_('CONSTRUCTION FINANCE / REVIEW DESK'))
 section=choice(st.radio,_('Workspace'),['Document review','Evidence & benchmark','Satellite histories','Pilot plan'],'section','Document review',format_func=_,label_visibility='collapsed')
 st.divider();st.caption(_('Public prototype')+' · 26.12.2026')
 st.caption(_('Example records are synthetic. Public satellite histories are exploratory.'))
st.radio('Til / Language',list(LANGUAGES),index=list(LANGUAGES).index(LANG),format_func=LANGUAGES.get,horizontal=True,label_visibility='collapsed',key='lang')
st.caption(_('LAILAK / EVIDENCE BEFORE THE NEXT FUNDING DECISION'))
st.caption(_('Public demonstration. Use sample or redacted documents. Uploaded files are processed on this app server for the review; do not upload confidential bank or customer records.'))
if section=='Document review':
 st.title(_('Check the request. Trace every finding.'))
 st.write(_('Compare a funding request with its supporting invoices, work report and the bank’s own project file. Inspect the original pages and export a review pack.'))
 source=choice(st.segmented_control,_('Choose input'),['Synthetic example','Upload documents'],'source','Synthetic example',format_func=_)
 inputs=[];saved={};form_key='upload_'
 if source=='Synthetic example':
  packet=choice(st.selectbox,_('Example packet'),list(PACKETS),'packet',list(PACKETS)[0],format_func=_)
  folder=ROOT/'examples'/PACKETS[packet];form_key=folder.name+'_'
  if (folder/'project.json').exists():saved=clean_project(json.loads((folder/'project.json').read_text(encoding='utf-8')))
  inputs=[{'name':p.name,'data':p.read_bytes()} for p in sorted(folder.iterdir()) if p.suffix in ('.pdf','.png','.jpg')]
  st.info(_(PACKET_NOTES.get(folder.name,'Invented demonstration records. The clean packet should have no consistency flags. The second packet repeats an invoice and lists more support than the requested amount.')))
  with st.expander(_('Download these documents and check them yourself')):
   buffer=BytesIO()
   with zipfile.ZipFile(buffer,'w') as z:
    for f in inputs:z.writestr(f['name'],f['data'])
   st.download_button(_('Download sample packet'),buffer.getvalue(),'lailak_synthetic_packet.zip')
 else:
  uploaded=st.file_uploader(_('Public or redacted PDFs and scans · up to 5 pages per PDF'),type=['pdf','png','jpg','jpeg'],accept_multiple_files=True,key='documents')
  if len(uploaded)>8:st.error(_('Please review at most eight documents at a time.'));st.stop()
  inputs=[{'name':f'{i+1:02d}_'+Path(f.name).name,'data':f.getvalue()} for i,f in enumerate(uploaded)]
  saved_file=st.file_uploader(_('Saved project file (optional)'),type=['json'],key='project_json')
  if saved_file:
   try:saved=clean_project(json.loads(saved_file.getvalue().decode('utf-8')));form_key='upload_'+hashlib.sha256(saved_file.getvalue()).hexdigest()[:8]+'_'
   except ValueError as e:st.error(_('The project file could not be read.')+' '+(_('It is not valid JSON.') if isinstance(e,(json.JSONDecodeError,UnicodeDecodeError)) else _(e.args[0])))
 cloud_state_path=ROOT/'benchmark/baidu_adapter_check.json'
 cloud_blocked=cloud_state_path.exists() and json.loads(cloud_state_path.read_text()).get('live_adapter_status')=='blocked_by_anonymous_gpu_quota'
 provider="local"
 if source=="Synthetic example" and any(f['name'].endswith('.png') for f in inputs):
  reader=choice(st.selectbox,_('OCR engine for synthetic scans'),['Server scan reader','Baidu Unlimited OCR 2 — official cloud demo'],'ocr','Server scan reader',format_func=_)
  provider="baidu" if reader.startswith("Baidu") else "local"
  if provider=="baidu":
   if cloud_blocked:st.warning(_('Baidu’s public demo quota is currently exhausted. Use Server scan reader to run this packet; the completed Baidu trials and raw outputs are on the benchmark screen.'))
   else:st.info(_('Only generated sample scans will be sent to Baidu’s official Hugging Face demo. Shared GPU availability and queue times can vary.'))
 project=project_form(saved,form_key)
 signature=hashlib.sha256(b''.join(f['name'].encode()+f['data']+provider.encode() for f in inputs)).hexdigest()
 if st.button(_('Extract and review'),type='primary',key='run',disabled=not inputs or (provider=='baidu' and cloud_blocked)):
  documents=[]
  with st.status(_('Reading source documents...'),expanded=True) as status:
   for i,f in enumerate(inputs):
    st.write(f['name'])
    if len(f['data'])>5_000_000:st.error(_('File exceeds 5 MB demo limit.'));st.stop()
    with tempfile.TemporaryDirectory() as tmp:
     path=Path(tmp)/f['name'];path.write_bytes(f['data'])
     try:documents.append(extract(path,provider=provider))
     except Exception as e:st.error(_(e.args[0]) if e.args and isinstance(e.args[0],str) else str(e));st.stop()
   st.session_state['review']={'signature':signature,'documents':documents}
   status.update(label=_('Review ready'),state='complete',expanded=False)
 active=st.session_state.get('review')
 if active and active['signature']==signature:
  # The checks run again on every change, so an edit to the project file shows at once.
  result=review(active['documents'],project,today=as_date(project['review_date']));docs=result['documents']
  counts={s:sum(x['result']==s for x in result['checks']) for s in (PASSED,QUESTION,NOT_CHECKED)}
  a,b,c,d=st.columns([1,1,1.7,1.7])
  a.metric(_('Source documents'),len(docs));b.metric(_('Items to clarify'),len(result['findings']))
  c.metric((_('Requested')+' '+(result['currency'] or '')).strip(),money(result['requested_amount'],'') if result['requested_amount'] else _('Unverified'))
  d.metric(_('Listed support'),money(result['listed_total'],'') if result['listed_total'] else _('Unverified'))
  st.subheader(_('What needs attention'))
  if not result['findings']:st.success(_('No inconsistency found by the current rules. Authenticity and completed work still need confirmation.'))
  if counts[NOT_CHECKED]:st.info(_('Checks that could not be done: {n}. Information is missing or does not match. See “What was checked” below.',n=counts[NOT_CHECKED]))
  for finding in result['findings']:
   with st.container(border=True):
    st.markdown('**'+title(finding)+'**')
    st.write(_(finding['message']))
    st.caption(_('Sources')+': '+' · '.join(cite(x) for x in finding['sources']))
  st.subheader(_('What was checked'))
  st.caption(_('{passed} passed · {questions} need a question · {blank} could not be checked',passed=counts[PASSED],questions=counts[QUESTION],blank=counts[NOT_CHECKED]))
  st.dataframe(pd.DataFrame([{_('Area'):_(x['group']),_('Check'):_(x['check']),_('Result'):_(x['result']),_('Detail'):_(x['detail'])} for x in result['checks']]),hide_index=True,width='stretch',height=36*(len(result['checks'])+1)+2,column_config={_('Result'):st.column_config.Column(width=135)})
  askable=letter.for_borrower(result['findings'])
  if result['findings']:
   st.subheader(_('Question letter to the borrower'))
   if len(askable)<len(result['findings']):st.caption(_('Some items need a correction by the reviewer, so they are not in the letter.'))
  if askable:
   language=st.radio(_('Letter language'),list(letter.LANGUAGES),horizontal=True,key='letter_language')
   chosen=choice(st.multiselect,_('Questions to include'),list(range(len(askable))),'questions_'+hashlib.sha256(json.dumps(askable,ensure_ascii=False).encode()).hexdigest()[:12],list(range(len(askable))),format_func=lambda i:f'{i+1}. {title(askable[i])}')
   draft=letter.draft(result,[askable[i] for i in sorted(chosen)],letter.LANGUAGES[language],sample=source=='Synthetic example')
   edited=st.text_area(_('Draft letter'),draft,height=460,key='letter_'+hashlib.sha256(draft.encode()).hexdigest()[:12])
   st.caption(_('Read and edit the draft before using it. Changing the language, the questions or the project file writes a new draft. The app does not send anything.'))
   st.download_button(_('Download letter (TXT)'),edited.encode('utf-8-sig'),f'lailak_questions_{letter.LANGUAGES[language]}.txt','text/plain',disabled=not chosen)
  st.subheader(_('Check the extracted fields against the page'))
  selected=st.selectbox(_('Source document'),[d['file'] for d in docs],index=next((i for i,d in enumerate(docs) if d.get('changes')),0),key='shown_'+signature[:12])
  doc=next(d for d in docs if d['file']==selected);f=next(f for f in inputs if f['name']==selected)
  left,right=st.columns([1.25,1])
  with left:
   if selected.lower().endswith('.pdf'):
    pdf=fitz.open(stream=f['data'],filetype='pdf');pn=st.number_input(_('Page'),min_value=1,max_value=len(pdf),step=1,key='page_'+signature[:12]+selected)
    st.image(pdf[pn-1].get_pixmap(dpi=110).tobytes('png'),caption=selected+' · '+_('page {n}',n=pn));pdf.close()
   else:st.image(f['data'],caption=selected)
  with right:
   table=[{_('Field'):field_label(k),_('Extracted value'):_('yes') if v is True else str(v),_('Source page'):doc['references'].get(k,{}).get('page')} for k,v in doc['fields'].items() if not k.endswith('_raw')]
   st.dataframe(pd.DataFrame(table),hide_index=True,width='stretch')
   if doc.get('items'):
    st.markdown('**'+_('Item lines')+'**')
    st.dataframe(pd.DataFrame([{_('Item'):x['name'],_('Quantity'):x.get('quantity','?')+' '+x.get('unit',''),_('Price without VAT'):money(x['price'],'') if 'price' in x else '?',_('Value with VAT'):money(x['gross'],'') if 'gross' in x else '?'} for x in doc['items']]),hide_index=True,width='stretch')
   if any(k.endswith('_requires_review') and v for k,v in doc['fields'].items()):st.warning(_('Identifier contains Cyrillic characters. Compare it carefully with the source before matching records.'))
   st.caption(_('Extraction')+': '+', '.join(sorted({_(p['method']) for p in doc['pages']}))+(', '+_('official invoice form') if doc.get('form')=='official' else '')+f" · {doc['seconds']:.2f}s")
   with st.expander(_('Original extracted text and regions')):
    for page in doc['pages']:
     st.markdown('**'+_('page {n}',n=page['page']).capitalize()+'**');st.code(page['text'],language=None)
   st.download_button(_('Download original source'),f['data'],selected,key='source_dl')
  if doc.get('changes'):
   st.markdown('**'+_('Two versions inside this PDF')+'**')
   with fitz.open(stream=evidence.earlier_versions(f['data'])[0],filetype='pdf') as old,fitz.open(stream=f['data'],filetype='pdf') as sent:
    pictures=evidence.version_pictures(old,sent) or [p[0].get_pixmap(dpi=110).tobytes('png') for p in (old,sent)]
   for picture,label in zip(pictures,('First saved version','Version that was sent')):st.image(picture,caption=_(label),width='stretch')
  earlier=evidence.earlier_picture(doc['photo'],project,evidence.picture_size(f['data'])) if doc.get('photo') else None
  if earlier:
   st.markdown('**'+_('Compare the two photos')+'**');one,two=st.columns(2)
   one.image(earlier[0],caption=_('Earlier photo in the bank’s file, a small grey copy: {where}',where=earlier[1]),width='stretch');two.image(f['data'],caption=selected,width='stretch')
  st.subheader(_('Record the reviewer’s next action'))
  action=choice(st.selectbox,_('Action'),['Request clarification','Order site inspection','Refer to credit team','Record review; await next update'],'action','Request clarification',format_func=_)
  note=st.text_area(_('Review notes'),placeholder=_('Which discrepancy needs an explanation? Which document or inspection would settle it?'),key='notes')
  confirmed=st.checkbox(_('I checked the extracted amounts and identifiers against the source pages.'),key='confirmed')
  exported=copy.deepcopy(result);exported['project_file']=project;exported['human_review']={'action':action,'notes':note,'fields_checked':confirmed}
  st.download_button(_('Download review record (JSON)'),json.dumps(exported,ensure_ascii=False,indent=2),'lailak_review.json','application/json')
  st.download_button(_('Project file for the next request (JSON)'),json.dumps(next_project(docs,project,as_date(project['review_date'])),ensure_ascii=False,indent=2),'lailak_project_file_next.json','application/json',key='next_file')
  st.caption(_('Use it if this request is paid in full. It remembers these invoices, photos, quantities and payments, so the next request is compared with them.'))
  safe=lambda text,**params:html.escape(_(text,**params))
  summary=f'<html lang="{LANG}"><meta charset="utf-8"><title>'+safe('Lailak / funding review')+'</title><body style="font:16px/1.5 sans-serif;max-width:900px;margin:40px auto"><h1>'+safe('Lailak / funding review')+'</h1><p>'+safe('Prototype consistency review. Human verification required.')+'</p>'
  for finding in result['findings']:
   summary+='<h2>'+html.escape(title(finding))+'</h2><p>'+safe(finding['message'])+'</p><p>'+safe('Sources')+': '+html.escape(', '.join(cite(x) for x in finding['sources']))+'</p>'
  summary+='<h2>'+safe('What was checked')+'</h2><table border="1" cellpadding="6" style="border-collapse:collapse"><tr>'+''.join('<th>'+safe(x)+'</th>' for x in ('Check','Result','Detail'))+'</tr>'+''.join('<tr>'+''.join('<td>'+safe(x[k])+'</td>' for k in ('check','result','detail'))+'</tr>' for x in result['checks'])+'</table>'
  summary+='<h2>'+safe('Reviewer action')+'</h2><p>'+safe(action)+'</p><p>'+html.escape(note)+'</p><h2>'+safe('Limitations')+'</h2><ul>'+''.join('<li>'+safe(x)+'</li>' for x in result['limits'])+'</ul></body></html>'
  st.download_button(_('Download printable review (HTML)'),summary,'lailak_review.html','text/html')
 st.caption(_('Reads embedded PDF text directly; scans use a pretrained reader. Fields are found by their labels, and on the official invoice form by position. Findings use arithmetic and matching rules. The form reader was tested on invented invoices drawn in the official layout, not on real ones. Funding decisions remain with the bank.'))
elif section=='Evidence & benchmark':
 st.title(_('Results you can inspect.'))
 st.write(_('The published test set contains generated invoices with known answers. The 69/72 and 36/36 scores below were measured using the Mac Apple Vision workflow. This hosted edition uses a different scan reader, Tesseract. Those historical scores are not its measured accuracy.'))
 st.caption(_('These scores belong to the parser version named below. Tax ID, buyer, contractor and earlier-payment fields were added on 25 December 2026, and the official invoice form on 26 December 2026. They are not part of this benchmark.'))
 p=ROOT/'benchmark/results.json'
 if p.exists():
  r=json.loads(p.read_text());a,b,c=st.columns(3)
  a.metric(_('Exact fields on this set'),f"{r['fields_correct']} / {r['fields_total']}")
  b.metric(_('Complete documents'),f"{r['complete_documents']} / {r['documents']}")
  c.metric(_('Median extraction'),f"{r['median_seconds']:.2f}s")
  rows=[]
  for d in r['results']:
   wrong=[k for k,v in d['checks'].items() if not v['correct']]
   rows.append({_('Document'):d['file'],_('Language'):d['language'],_('Format'):d['quality'],_('Correct fields'):sum(v['correct'] for v in d['checks'].values()),_('Fields'):len(d['checks']),_('Errors'):', '.join(wrong) or _('None'),_('Seconds'):d['seconds']})
  st.dataframe(pd.DataFrame(rows),hide_index=True,width='stretch')
  st.warning(_('The templates share label families with the parser, and defects discovered in the first run were used to improve it. This is a transparent regression benchmark, not a blind real-world accuracy estimate.'))
  st.download_button(_('Download benchmark with every answer'),p.read_bytes(),'benchmark_results.json')
  with st.expander(_('Packet checks and reproducibility')):
   st.json(r['packets']);st.code(r['parser_sha256'])
  buffer=BytesIO()
  with zipfile.ZipFile(buffer,'w') as z:
   for f in sorted((ROOT/'benchmark/test').iterdir()):z.writestr(f.name,f.read_bytes())
   z.writestr('manifest.json',(ROOT/'benchmark/manifest.json').read_bytes())
  st.download_button(_('Download test documents and answer key'),buffer.getvalue(),'lailak_test_documents.zip')
 measured=ROOT/'benchmark/december_2026.json'
 if measured.exists():
  st.subheader(_('New tests, 26 December 2026'))
  m=json.loads(measured.read_text(encoding='utf-8'))
  for x in m['tests']:
   with st.container(border=True):
    st.markdown('**'+_(x['what'])+'**');st.markdown(_(x['result']))
    st.caption('**'+_('Test documents')+':** '+_(x['data'])+'  \n**'+_('Limit of this test')+':** '+_(x['limit']))
  st.caption(_('Real expert reviews are public ministry documents. We do not publish them or name the companies. Invoices in these tests are invented.'))
  deals=materials.deals()
  if deals:st.markdown(_('Exchange prices in the app: {n} deals, {first} to {last}. Source: {link}',n=sum(d[4] for d in deals),first=f'{min(d[5] for d in deals):%d.%m.%Y}',last=f'{max(d[5] for d in deals):%d.%m.%Y}',link='[www.uzex.uz](https://uzex.uz/Trade/List)'))
 st.subheader(_('Fresh layout challenge / parser frozen'))
 challenge=ROOT/'benchmark/frozen_holdout/results.json'
 if challenge.exists():
  h=json.loads(challenge.read_text())
  st.metric(_('Exact fields on new synthetic layouts'),str(h['fields_correct'])+' / '+str(h['fields_total']))
  st.caption(_('Six generated row-table documents, three languages, native PDFs and scans. The parser hash was fixed before testing and was not changed after seeing this result. These are still synthetic documents, not an external bank holdout.'))
  st.download_button(_('Download frozen challenge results'),challenge.read_bytes(),'frozen_challenge_results.json')
 st.subheader(_('Baidu Unlimited OCR 2 / official-model trial'))
 probe=ROOT/'benchmark/baidu_probe_result.json'
 if probe.exists():
  data=json.loads(probe.read_text());events=[json.loads(e[6:]) for e in data.get('events',[]) if e.startswith('data: ')]
  raw=events[-1][0].get('text','') if events and isinstance(events[-1],list) else ''
  clean=re.sub(r'<[^>]+>|(?:header|text|title|footer|table)\[[^\]]*\]','',raw)
  fields=parse_text(clean)
  if fields:
   st.success(_('The official model returned the synthetic invoice. Its six expected fields can be checked below.'))
   st.json(fields);st.caption(_('Observed wall time: {n} seconds including remote queue and network. One synthetic page; no broad accuracy or production latency claim.',n=data['seconds']))
   st.image(str(ROOT/'benchmark/baidu_probe.png'),width=550)
   with st.expander(_('Original model output')):st.code(raw,language=None)
  else:st.write(data.get('status'));st.json(data)
 language_results=ROOT/'benchmark/baidu_language_results.json'
 if language_results.exists():
  lr=json.loads(language_results.read_text())
  st.markdown('**'+_('Additional official-model language trials')+'**')
  st.dataframe(pd.DataFrame([{_('Language'):x['language'],_('Exact fields'):str(x.get('correct',0))+' / '+str(x.get('total',6)),_('Observed seconds'):x['seconds'],_('Status'):x['status']} for x in lr]),hide_index=True,width='stretch')
  st.caption(_('English, Russian and Uzbek Latin: 18 of 18 fields across three generated pages. This small test is not a general accuracy estimate or a fair model comparison with the larger local test.'))
 st.caption(_('The working upload workflow uses the server scan reader. The Baidu trial is a separate recorded experiment on synthetic data. A production Baidu deployment is not connected.'))
elif section=='Satellite histories':
 st.title(_('Site evidence with a corrected method.'))
 summary=ROOT/'satellite/summary.json'
 if summary.exists():
  st.dataframe(pd.DataFrame(json.loads(summary.read_text())),hide_index=True,width='stretch')
  options=list((ROOT/'satellite').glob('*_monthly.csv'))
  if options:
   f=st.selectbox(_('Example'),options,key='satellite',format_func=lambda p:p.stem.replace('_monthly','').replace('_',' ').title())
   df=pd.read_csv(f,index_col='month');df.index=pd.to_datetime(df.index)
   if 'vv_db' in df:
    st.subheader(_('One radar track and pass'));st.line_chart(df[['vv_db']])
   if 'ndvi' in df:
    st.subheader(_('Pixel-masked vegetation index'));st.line_chart(df[['ndvi']])
   st.download_button(_('Download corrected observations'),f.read_bytes(),f.name)
   st.caption(_('Fixed Sentinel-1A track 173 ascending / IW. Optical data uses a common 20m grid, cloud/shadow/snow rejection and processing-baseline offsets. Missing values remain missing.'))
 else:st.info(_('The corrected satellite rerun is still processing.'))
 st.warning(_('These are public examples with no independently verified construction labels or crop records. The rerun repairs extraction; it does not establish stage accuracy. Native boundaries remain to be verified.'))
else:
 st.title(_('The next evidence must come from a lender.'))
 st.write(_('First pilot: one construction funding-review workflow. Obtain an approved historical request, the documents the officer used, and the actual review outcome.'))
 st.markdown(_('1. Compare preparation and review time with and without Lailak.\n2. Count extraction corrections, false flags and missed discrepancies.\n3. Test whether adding satellite evidence changes a useful action.\n4. Agree the success criteria with the budget owner before evaluating cases.'))
 st.info(_('Proposed target: reduce total preparation and review time by 30%, including corrections. This is a target, not an achieved saving.'))
 st.write(_('Our current examples and document tests use synthetic or public data. No banker assessment, customer traction or paid pilot has been claimed.'))
 st.caption(_('Buyer escrow is held until commissioning; a bank’s construction loan can have separate tranche conditions. Confirm those conditions for each lending product.'))
