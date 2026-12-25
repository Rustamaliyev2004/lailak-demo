"""Local document evidence extraction and deterministic review. No credit decisions."""
from pathlib import Path
from decimal import Decimal, InvalidOperation
import hashlib, json, re, subprocess, tempfile, time,sys,shutil,csv,io
import pymupdf as fitz
from identity import tax_id,parse_date,compare_invoices,names_alike
from project_checks import Report,PASSED,QUESTION,NOT_CHECKED,LIMITS,PROJECT_FILE,money,check_status,check_budget
ROOT=Path(__file__).parent
ALIASES={
"project_id":["Project ID","Project reference","Loyiha ID","Loyiha kodi","Код проекта","Проект"],
"invoice_id":["Invoice ID","Invoice number","Invoice no","Hisob-faktura raqami","Faktura raqami","Номер счета","Счет-фактура","Счёт-фактура"],
"date":["Date","Issue date","Sana","Hujjat sanasi","Дата","Дата документа"],
"supplier":["Supplier","Vendor","Yetkazib beruvchi","Ta'minotchi","Поставщик","Продавец"],
"amount":["Invoice total","Total amount","Amount","Jami summa","Summa","Итого","Сумма","Всего"],
"requested_amount":["Requested amount","Funding requested","So'ralgan summa","Sorov summasi","Запрашиваемая сумма","Сумма заявки"],
"claimed_stage":["Reported stage","Claimed stage","Bosqich","Bajarilgan ish","Этап","Выполненные работы"],
"currency":["Currency","Valyuta","Валюта"],
"seller_tin":["Seller STIR","Supplier STIR","Seller tax ID","Supplier tax ID","Yetkazib beruvchi STIR","Sotuvchi STIR","ИНН поставщика","ИНН продавца","СТИР поставщика","СТИР продавца"],
"buyer":["Buyer","Xaridor","Sotib oluvchi","Покупатель"],
"buyer_tin":["Buyer STIR","Buyer tax ID","Xaridor STIR","Sotib oluvchi STIR","ИНН покупателя","СТИР покупателя"],
"borrower":["Borrower","Qarz oluvchi","Заемщик","Заёмщик"],
"borrower_tin":["Borrower STIR","Borrower tax ID","Qarz oluvchi STIR","ИНН заемщика","ИНН заёмщика"],
"contractor":["Contractor","Pudratchi","Подрядчик"],
"contractor_tin":["Contractor STIR","Contractor tax ID","Pudratchi STIR","ИНН подрядчика"],
"paid_before":["Paid earlier","Previously paid","Avval to'langan","Ранее оплачено"],
}
# A bare "STIR" or "INN" line belongs to the company named just before it.
BARE_TAX_ID=re.compile(r"^(?:STIR|СТИР|INN|ИНН|Tax ID)\s*(?::|=|#)\s*(.+)$",re.I)
PARTY_OF={"supplier":"seller_tin","buyer":"buyer_tin","borrower":"borrower_tin","contractor":"contractor_tin"}
def normalize_amount(value):
 s=str(value).strip().replace("\u00a0"," ").replace("\u202f"," ")
 s=re.sub(r"(UZS|USD|EUR|RUB|SO['‘’]?M|СУМ|СЎМ|РУБ)","",s,flags=re.I).strip()
 if not s or re.search(r"[A-Za-zА-Яа-я]",s):return None
 s=s.replace(" ","").replace("'","").replace("’","")
 if not re.fullmatch(r"[+-]?\d[\d.,]*",s):return None
 if "," in s and "." in s:
  if s.rfind(",")>s.rfind("."):s=s.replace(".","").replace(",",".")
  else:s=s.replace(",","")
 elif "," in s:
  # Repeated groups of 3 are thousands; trailing 1-2 digits are decimal.
  if re.fullmatch(r"[+-]?\d{1,3}(,\d{3})+",s):s=s.replace(",","")
  elif s.count(",")==1 and len(s.split(",")[1]) in (1,2):s=s.replace(",",".")
  else:return None
 try:
  n=Decimal(s)
  return str(n.quantize(Decimal("0.01"))) if n.is_finite() else None
 except InvalidOperation:return None
def parse_text(text):
 text=re.sub("[\u00ad\u2010-\u2015\u2212]","-",text)
 lines=[x.strip().replace("’","'").replace("‘","'") for x in text.splitlines() if x.strip()]
 fields={}
 bare={};party=None;order_known=True
 for line in lines:
  for key in PARTY_OF:
   if any(re.match(r"^"+re.escape(a)+r"\s*(?::|=|#)",line,re.I) for a in ALIASES[key]):party=PARTY_OF[key]
  m=BARE_TAX_ID.match(line)
  if m and party:bare.setdefault(party,[]).append(m.group(1).strip())
  elif m:order_known=False
 # If a number comes before any company name, the layout is unclear. Leave it unread, do not guess.
 if not order_known:bare={}
 for key,aliases in ALIASES.items():
  found=[]
  for i,line in enumerate(lines):
   for alias in sorted(aliases,key=len,reverse=True):
    m=re.match(r"^"+re.escape(alias)+r"\s*(?::|=|#)\s*(.*)$",line,re.I)
    if m:
     value=m.group(1).strip()
     # A blank name must not swallow the next label, for example "Buyer:" then "STIR: ...".
     if not value and i+1<len(lines) and key not in ("project_id","invoice_id","date","supplier","amount","requested_amount","claimed_stage","currency") and re.match(r"^[^:]{1,40}:",lines[i+1]):break
     if not value and i+1<len(lines):value=lines[i+1]
     if value:found.append(value)
     break
  found+=bare.get(key,[])
  if found:fields[key]=found[0]
  if len(set(found))>1:fields[key+"_ambiguous"]=True
 for key in ("project_id","invoice_id"):
  if key in fields and re.search("[А-Яа-я]",str(fields[key])):fields[key+"_requires_review"]=True
 for key in PARTY_OF.values():
  if key in fields:
   valid=tax_id(fields[key])
   if valid:fields[key]=valid
   else:fields[key+"_invalid"]=True
 for key in ("amount","requested_amount","paid_before"):
  if key in fields:
   fields[key+"_raw"]=fields[key];fields[key]=normalize_amount(fields[key])
 # 2026-10-01 and 01.10.2026 are read. Other formats remain explicitly unnormalised.
 if "date" in fields:
  parsed=parse_date(fields["date"])
  if parsed:fields["date"]=parsed.isoformat()
  else:fields["date_unverified"]=True
 return fields
def ocr_image(path,provider="local"):
 if provider=="baidu":
  from baidu_backend import read_public_sample
  return read_public_sample(path)

 if sys.platform!='darwin' or not (ROOT/'vision_ocr').exists():
  binary=shutil.which('tesseract')
  if not binary:raise RuntimeError("Scan OCR is not installed on this server. Embedded-text PDFs can still be processed.")
  proc=subprocess.run([binary,str(path),'stdout','-l','eng+rus+uzb','--psm','6','tsv'],capture_output=True,text=True,timeout=45)
  if proc.returncode:raise RuntimeError("Server scan reader failed. Try a clearer page or an embedded-text PDF.")
  groups={}
  for row in csv.DictReader(io.StringIO(proc.stdout),delimiter='\t'):
   text=(row.get('text') or '').strip()
   if not text:continue
   key=(row.get('page_num'),row.get('block_num'),row.get('par_num'),row.get('line_num'))
   groups.setdefault(key,[]).append(row)
  result=[]
  for rows in groups.values():
   x=min(int(r['left']) for r in rows);y=min(int(r['top']) for r in rows)
   right=max(int(r['left'])+int(r['width']) for r in rows);bottom=max(int(r['top'])+int(r['height']) for r in rows)
   confs=[float(r['conf']) for r in rows if float(r['conf'])>=0]
   result.append({'text':' '.join(r['text'] for r in rows),'confidence':sum(confs)/len(confs)/100 if confs else None,'bbox':[x,y,right,bottom],'bbox_units':'pixels'})
  return result
 binary=ROOT/'vision_ocr'
 proc=subprocess.run([str(binary),str(path)],capture_output=True,text=True,timeout=45)
 if proc.returncode:raise RuntimeError("Local scan reader failed.")
 return json.loads(proc.stdout)

def extract(path,force_ocr=False,provider="local"):
 path=Path(path);start=time.perf_counter();pages=[]
 if path.suffix.lower()==".pdf":
  with fitz.open(path) as doc:
   if doc.needs_pass:raise ValueError("Encrypted PDF: supply an unlocked public or approved sample.")
   if len(doc)>5:raise ValueError("Public demo limit: 5 pages per PDF.")
   with tempfile.TemporaryDirectory() as tmp:
    for i,page in enumerate(doc):
     text=page.get_text(sort=True)
     if force_ocr or len(text.strip())<25:
      image=Path(tmp)/f"p{i}.png";page.get_pixmap(dpi=180).save(image)
      records=ocr_image(image,provider=provider)
      text="\n".join(r["text"] for r in records)
      method=("Apple Vision OCR" if sys.platform=="darwin" and (ROOT/"vision_ocr").exists() else "Tesseract server OCR") if provider=="local" else "Baidu Unlimited OCR 2 official demo"
     else:
      records=[{"text":b[4],"bbox":list(b[:4]),"confidence":None} for b in page.get_text("blocks") if len(b)>4]
      method="Embedded PDF text"
     fields=parse_text(text)
     pages.append({"page":i+1,"text":text,"fields":fields,"method":method,"regions":records})
 else:
  records=ocr_image(path,provider=provider);text="\n".join(r["text"] for r in records)
  pages=[{"page":1,"text":text,"fields":parse_text(text),"method":(("Apple Vision OCR" if sys.platform=="darwin" and (ROOT/"vision_ocr").exists() else "Tesseract server OCR") if provider=="local" else "Baidu Unlimited OCR 2 official demo"),"regions":records}]
 merged={}
 for page in pages:
  for k,v in page["fields"].items():
   if k not in merged:merged[k]=v
   elif merged[k]!=v:merged[k+"_ambiguous"]=True
 lower=" ".join(p["text"].lower() for p in pages)
 kind="request" if "requested_amount" in merged else "invoice" if "invoice_id" in merged else "work_report" if "claimed_stage" in merged else "unknown"
 refs={k:{"file":path.name,"page":next(p["page"] for p in pages if k in p["fields"])} for k in merged}
 return {"file":path.name,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"kind":kind,"fields":merged,"references":refs,"pages":pages,"seconds":round(time.perf_counter()-start,3)}
def invoice_record(d):
 f=d["fields"]
 clean=lambda k:f.get(k) if not f.get(k+"_ambiguous") else None
 return {"file":d["file"],"supplier":str(f.get("supplier","")).strip(),"tin":tax_id(clean("seller_tin")),"number":clean("invoice_id"),"amount":Decimal(f["amount"]) if clean("amount") else None,"currency":str(f.get("currency","")).upper(),"date":parse_date(f.get("date"))}
def earlier_record(row):
 from project_checks import number,as_date
 return {"file":PROJECT_FILE,"supplier":str(row.get("supplier") or "").strip(),"tin":tax_id(row.get("tin")),"number":str(row.get("number") or "").strip(),"amount":number(row.get("amount")),"currency":str(row.get("currency") or "").upper(),"date":as_date(row.get("date")),"where":str(row.get("where") or "earlier request").strip()}
def review(documents,project=None,limits=None,today=None):
 """project is the bank's own file: record, budget, earlier invoices. Everything in it is optional."""
 from datetime import date
 project=project or {};limits={**LIMITS,**(limits or {})};today=today or date.today()
 report=Report();findings=report.findings
 invoices=[d for d in documents if d["kind"]=="invoice"];requests=[d for d in documents if d["kind"]=="request"]
 def cite(docs):return [{"file":d["file"],"page":d["references"].get("invoice_id",d["references"].get("requested_amount",{"page":1}))["page"]} for d in docs]
 def add(code,msg,docs,**data):report.find(code,msg,cite(docs),**data)
 def amount_text(r):
  return money(r["amount"],r["currency"]) if r["amount"] is not None else ""
 # Company and invoice identity. The tax ID decides; a name is used only when a tax ID is missing.
 records=[(d,invoice_record(d)) for d in invoices];group="Companies and invoices"
 BASIS={"tax_id":"The STIR is the same","name":"Matched by name only, because a STIR is missing"}
 def describe(kind,basis,a,b,sources,where=""):
  names=a["supplier"]+(" / "+b["supplier"] if b["supplier"] and b["supplier"]!=a["supplier"] else "")
  place=" It was already used in "+where+"." if where else ""
  common=dict(supplier=a["supplier"],names=names,tin=a["tin"] or b["tin"] or "",number=a["number"],other_number=b["number"],amount=amount_text(a),where=where)
  if kind=="repeated_invoice":report.find(kind,f"Invoice {a['number']} from {names} appears more than once. {BASIS[basis]}.{place} Verify whether this is a duplicate or a documented split.",sources,**common)
  elif kind=="possible_repeat":report.find(kind,f"{names}: invoices {a['number']} and {b['number']} have the same amount ({amount_text(a)}) and close dates or numbers. {BASIS[basis]}.{place} They may be two real deliveries. Ask for proof of both.",sources,**common)
  else:report.find(kind,f"Invoice {a['number']} from {a['supplier']} appears with two different tax IDs: {a['tin']} and {b['tin']}. Check both numbers on the source pages.",sources,**{**common,"other_tin":b["tin"]})
 for i,(d1,a) in enumerate(records):
  for d2,b in records[i+1:]:
   hit=compare_invoices(a,b)
   if hit:describe(*hit,a,b,cite([d1,d2]))
   if a["tin"] and a["tin"]==b["tin"] and a["supplier"] and b["supplier"] and not names_alike(a["supplier"],b["supplier"]):
    add("tax_id_name_mismatch",f"STIR {a['tin']} appears with two different names: {a['supplier']} and {b['supplier']}. Check which one is correct.",[d1,d2],tin=a["tin"],supplier=a["supplier"],other=b["supplier"])
 if len(invoices)<2:report.check(group,"Repeats in this request",PASSED if invoices else NOT_CHECKED,"Only one invoice." if invoices else "No invoice was recognised.")
 else:
  hits=[f for f in findings if f["code"] in ("repeated_invoice","possible_repeat","tax_id_conflict")]
  unread=[d["file"] for d,r in records if not r["number"] or not (r["tin"] or r["supplier"])]
  report.check(group,"Repeats in this request",QUESTION if hits else NOT_CHECKED if unread else PASSED,f"{len(hits)} pair(s) to ask about." if hits else "Supplier or invoice number not read: "+", ".join(unread)+"." if unread else f"{len(invoices)} invoices compared with each other.")
 earlier=[earlier_record(r) for r in project.get("earlier_invoices") or [] if str(r.get("number") or "").strip()]
 before=len(findings)
 for d,a in records:
  for old in earlier:
   hit=compare_invoices(a,old)
   if hit:describe(*hit,a,old,cite([d])+[{"file":PROJECT_FILE,"page":None,"where":"earlier invoice "+old["number"]+", "+old["where"]}],where=old["where"])
 if not earlier or not invoices:report.check(group,"Repeats from earlier requests",NOT_CHECKED,"No earlier invoices entered." if not earlier else "No invoice was recognised.")
 else:report.check(group,"Repeats from earlier requests",QUESTION if len(findings)>before else PASSED,f"Compared with {len(earlier)} earlier invoice(s).")
 bad=[d for d in documents if any(d["fields"].get(k+"_invalid") for k in PARTY_OF.values())]
 for d in bad:
  wrong=[d["fields"][k] for k in PARTY_OF.values() if d["fields"].get(k+"_invalid")]
  add("tax_id_invalid","A tax ID does not have 9 or 14 digits: "+", ".join(wrong)+". Check it on the source page.",[d],value=", ".join(wrong))
 with_tin=sum(1 for _,r in records if r["tin"])
 name_clash=any(f["code"] in ("tax_id_name_mismatch","tax_id_conflict") for f in findings)
 report.check(group,"Supplier STIR",QUESTION if bad or name_clash else PASSED if invoices and with_tin==len(invoices) else NOT_CHECKED,f"Read on {with_tin} of {len(invoices)} invoice(s)."+("" if with_tin==len(invoices) else " Names are used for the rest."))
 request_fields=requests[0]["fields"] if len(requests)==1 else {}
 allowed={tax_id(request_fields.get(k)) for k in ("borrower_tin","contractor_tin")}-{None}
 buyers=[(d,tax_id(d["fields"].get("buyer_tin"))) for d in invoices]
 if not allowed or not any(t for _,t in buyers):report.check(group,"Buyer on invoices",NOT_CHECKED,"The buyer's STIR or the borrower's STIR is missing.")
 else:
  others=[(d,t) for d,t in buyers if t and t not in allowed];blank=[d["file"] for d,t in buyers if not t]
  for d,t in others:add("buyer_mismatch",f"The buyer on invoice {d['fields'].get('invoice_id','')} has STIR {t}. This is neither the borrower nor the contractor in the request.",[d],number=d["fields"].get("invoice_id",""),tin=t,buyer=d["fields"].get("buyer",""))
  report.check(group,"Buyer on invoices",QUESTION if others else NOT_CHECKED if blank else PASSED,f"{len(others)} invoice(s) name another company." if others else "Buyer STIR missing: "+", ".join(blank)+"." if blank else "Every buyer is the borrower or the contractor.")
 # Document checks.
 group="Documents"
 for d in documents:
  required={"invoice":["project_id","invoice_id","date","supplier","amount","currency"],"request":["project_id","date","requested_amount","currency"],"work_report":["project_id","date","claimed_stage"]}.get(d["kind"],[])
  missing=[k for k in required if d["fields"].get(k) in (None,"") or d["fields"].get(k+"_ambiguous") or d["fields"].get(k+"_requires_review") or (k=="date" and d["fields"].get("date_unverified"))]
  if missing:add("missing_or_ambiguous","Verify extracted fields: "+", ".join(missing),[d],fields=missing)
  if d["kind"]=="unknown":add("unclassified_document","Document type was not recognised. Human classification is required.",[d])
 if not requests:add("missing_request","No funding request was recognised. Add the request before comparing totals.",documents[:1])
 if len(requests)>1:add("multiple_requests","Multiple funding requests were supplied; choose one request for this review.",requests)
 if not invoices:add("missing_invoices","No supporting invoice was recognised.",requests[:1])
 projects={d["fields"].get("project_id") for d in documents if d["fields"].get("project_id")}
 if len(projects)>1:add("project_mismatch","The documents name different projects: "+", ".join(sorted(projects)),documents,projects=", ".join(sorted(projects)))
 unclear=[f for f in findings if f["code"] in ("missing_or_ambiguous","unclassified_document","project_mismatch","missing_request","multiple_requests","missing_invoices")]
 report.check(group,"Required details",QUESTION if unclear else PASSED,f"{len(unclear)} item(s) to clear up." if unclear else f"{len(documents)} documents read.")
 currencies={d["fields"].get("currency","").upper() for d in invoices+requests if d["fields"].get("currency")}
 eligible=(len(requests)==1 and invoices and len(currencies)==1 and all(d["fields"].get("currency") and d["fields"].get("amount") is not None and not d["fields"].get("amount_ambiguous") for d in invoices) and requests[0]["fields"].get("requested_amount") is not None and not requests[0]["fields"].get("requested_amount_ambiguous"))
 total=None;requested=None
 if len(currencies)>1:add("currency_mismatch","Mixed currencies: totals were not compared. Supply a documented conversion.",invoices+requests)
 if eligible:
  total=sum(Decimal(d["fields"]["amount"]) for d in invoices);requested=Decimal(requests[0]["fields"]["requested_amount"])
  if any(Decimal(d["fields"]["amount"])<=0 for d in invoices):add("nonpositive_amount","A listed amount is zero or negative. Confirm credit-note treatment.",invoices)
  if total!=requested:add("total_mismatch",f"Requested {requested:,.2f}; listed support {total:,.2f}; difference {total-requested:,.2f} {next(iter(currencies))}. Partial financing may explain the difference; confirm it.",invoices+requests,requested=money(requested,next(iter(currencies))),listed=money(total,next(iter(currencies))))
  repeats=any(f["code"]=="repeated_invoice" for f in findings)
  report.check(group,"Invoices against the request",QUESTION if total!=requested or repeats else PASSED,"The totals differ." if total!=requested else "The totals match only because a repeated invoice is counted." if repeats else "The totals match.")
 else:report.check(group,"Invoices against the request",NOT_CHECKED,"An amount, a currency or the request is missing, or the currencies differ.")
 # Bank project file. It must belong to the same project before its numbers are used.
 file_id=str(project.get("project_id") or "").strip();ids={str(p).strip().upper() for p in projects}
 if file_id and ids and file_id.upper() not in ids:
  report.find("project_file_mismatch",f"The bank project file is for {file_id}, but the documents name {', '.join(sorted(projects))}. Status and budget were not checked.",[{"file":PROJECT_FILE,"page":None,"where":"project ID"}])
  project={}
 usable={k:v for k,v in request_fields.items() if not request_fields.get(k+"_ambiguous") and not request_fields.get(k+"_invalid")}
 check_status(report,project.get("record"),usable,today,limits)
 check_budget(report,project,usable,today,limits)
 return {"findings":findings,"checks":report.checks,"review_date":today.isoformat(),"invoice_count":len(invoices),"requested_amount":str(requested) if requested is not None else None,"listed_total":str(total) if total is not None else None,"currency":next(iter(currencies)) if len(currencies)==1 else None,"method":"Label-based field extraction, local pretrained OCR when needed, exact Decimal arithmetic and explicit rules.","limits":["Synthetic test examples do not establish performance on bank records.","A discrepancy requires clarification; it is not proof of fraud.","Amounts must be checked against source pages before a funding decision.","Project status and budget come from the bank's own file. The app does not look them up.","No construction percentage, structural safety or payment approval is inferred."],"documents":documents}
