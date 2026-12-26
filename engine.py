"""Local document evidence extraction and deterministic review. No credit decisions."""
from pathlib import Path
from decimal import Decimal, InvalidOperation
import hashlib, json, re, subprocess, tempfile, time,sys
import pymupdf as fitz
import einvoice
import evidence
import expert_review
import scan_reader
from PIL import Image
from materials import EXCHANGE,check_materials,standard_unit,unique_invoices
from identity import tax_id,parse_date,compare_invoices,names_alike
from texts import T
from contractor import check_contractor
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
def apple_reader():
 """The Mac's own scan reader, if this folder is on a Mac that has it. The public site uses Tesseract."""
 if sys.platform!="darwin":return None
 return next((p for p in (ROOT/"vision_ocr",ROOT.parent/"document_mvp"/"vision_ocr") if p.exists()),None)
def picture_of(page):
 """One PDF page as a picture. Tesseract needs about 3300 pixels on the long side, Apple Vision needs less."""
 return page.get_pixmap(dpi=180 if apple_reader() else max(72,int(min(280,3300*72/max(page.rect.width,page.rect.height)))))
def confirm_number(path,fields,refs,pages):
 """Tesseract can take N for M. A number that reads differently the second time is marked as unclear."""
 number=fields.get("invoice_id")
 if not number or fields.get("invoice_id_ambiguous"):return
 page=next(p for p in pages if p["page"]==refs["invoice_id"]["page"])
 if page["method"]!="Tesseract server OCR":return
 with tempfile.TemporaryDirectory() as tmp:
  picture=path
  if path.suffix.lower()==".pdf":
   picture=Path(tmp)/"page.png"
   with fitz.open(path) as doc:picture_of(doc[page["page"]-1]).save(picture)
  again=scan_reader.second_reading(picture,page["regions"],number)
 if again:fields["invoice_id"]=again
 else:fields["invoice_id_ambiguous"]=True;refs["invoice_id_ambiguous"]=refs["invoice_id"]
def ocr_image(path,provider="local"):
 if provider=="baidu":
  from baidu_backend import read_public_sample
  return read_public_sample(path)

 binary=apple_reader()
 if not binary:
  if not scan_reader.tesseract():raise RuntimeError(T("Scan OCR is not installed on this server. Embedded-text PDFs can still be processed."))
  try:return scan_reader.read(path)
  except (RuntimeError,subprocess.TimeoutExpired):raise RuntimeError(T("Server scan reader failed. Try a clearer page or an embedded-text PDF."))
 proc=subprocess.run([str(binary),str(path)],capture_output=True,text=True,timeout=45)
 if proc.returncode:raise RuntimeError(T("Local scan reader failed."))
 return json.loads(proc.stdout)

def file_changes(path,fields):
 """What an older version inside the same PDF says differently. An unreadable older version is skipped."""
 found={}
 for data in evidence.earlier_versions(path.read_bytes()):
  with tempfile.TemporaryDirectory() as tmp:
   old=Path(tmp)/"old.pdf";old.write_bytes(data)
   try:
    with fitz.open(old) as doc:
     if doc.needs_pass or len(doc)>30 or not any(p.get_text().strip() for p in doc):continue
     with fitz.open(path) as sent:gone=evidence.replaced_numbers(doc,sent)
    pairs=evidence.changes(extract(old,history=False)["fields"],fields)
    if gone and not pairs:pairs={"numbers":gone}
    for k,pair in pairs.items():found.setdefault(k,pair)
   except Exception:continue
 return found
def extract(path,force_ocr=False,provider="local",history=True):
 path=Path(path);start=time.perf_counter();pages=[];layout=[];lines=[];changes={};photo=None
 if path.suffix.lower()==".pdf":
  with fitz.open(path) as doc:
   if doc.needs_pass:raise ValueError(T("Encrypted PDF: supply an unlocked public or approved sample."))
   # An expert review is often longer. Its text is embedded, so it is fast to read.
   if len(doc)>5 and not (len(doc)<=30 and expert_review.is_review(doc[0].get_text())):raise ValueError(T("Public demo limit: 5 pages per PDF."))
   with tempfile.TemporaryDirectory() as tmp:
    for i,page in enumerate(doc):
     text=page.get_text(sort=True)
     if force_ocr or len(text.strip())<25:
      image=Path(tmp)/f"p{i}.png";picture=picture_of(page);picture.save(image)
      records=ocr_image(image,provider=provider)
      text="\n".join(r["text"] for r in records)
      method=("Apple Vision OCR" if apple_reader() else "Tesseract server OCR") if provider=="local" else "Baidu Unlimited OCR 2 official demo"
      if provider=="local":layout.append((einvoice.scan_words(records,i+1,picture.width,picture.height),picture.height))
     else:
      records=[{"text":b[4],"bbox":list(b[:4]),"confidence":None} for b in page.get_text("blocks") if len(b)>4]
      method="Embedded PDF text"
      layout.append((einvoice.pdf_words(page,i+1),page.rect.height))
     fields=parse_text(text)
     pages.append({"page":i+1,"text":text,"fields":fields,"method":method,"regions":records})
 else:
  with Image.open(path) as picture:paper=evidence.paper_share(picture)
  # A site photo is not sent to the text reader.
  records=[] if paper<0.15 else ocr_image(path,provider=provider);text="\n".join(r["text"] for r in records)
  if provider=="local":
   picture=fitz.Pixmap(str(path));layout.append((einvoice.scan_words(records,1,picture.width,picture.height),picture.height))
  pages=[{"page":1,"text":text,"fields":parse_text(text),"method":(("Apple Vision OCR" if apple_reader() else "Tesseract server OCR") if provider=="local" else "Baidu Unlimited OCR 2 official demo"),"regions":records}]
 merged={}
 for page in pages:
  for k,v in page["fields"].items():
   if k not in merged:merged[k]=v
   elif merged[k]!=v:merged[k+"_ambiguous"]=True
 lower=" ".join(p["text"].lower() for p in pages)
 kind="request" if "requested_amount" in merged else "invoice" if "invoice_id" in merged else "work_report" if "claimed_stage" in merged else "unknown"
 refs={k:{"file":path.name,"page":next(p["page"] for p in pages if k in p["fields"])} for k in merged}
 # The official invoice form has side-by-side companies and a table, so it is read by position.
 official=einvoice.read_invoice(einvoice.stack(layout))
 if official:
  kind="invoice";merged,where=official;lines=[{k:str(v) for k,v in x.items()} for x in einvoice.read_items(einvoice.stack(layout))]
  refs={k:{"file":path.name,"page":where[k]} for k in merged}
  for page in pages:page["fields"]={k:v for k,v in merged.items() if where[k]==page["page"]}
 review_fields=expert_review.read("\n".join(p["text"] for p in pages)) if kind!="invoice" else None
 if review_fields:
  kind="expert_review";merged=review_fields;cost=merged.get("approved_cost")
  refs={k:{"file":path.name,"page":expert_review.page_of(Decimal(cost),[p["text"] for p in pages]) if k.startswith("approved_cost") else 1} for k in merged}
  for page in pages:page["fields"]={k:v for k,v in merged.items() if refs[k]["page"]==page["page"]}
 if kind=="unknown" and path.suffix.lower()!=".pdf" and paper<0.4 and sum(c.isalpha() for c in pages[0]["text"])<80:
  kind="photo";photo=evidence.read_photo(path);pages[0]["method"]="Photo, not read as text"
  merged={k:str(photo[k]) for k in ("taken","latitude","longitude") if k in photo};refs={k:{"file":path.name,"page":1} for k in merged}
 if history and path.suffix.lower()==".pdf" and not force_ocr:changes=file_changes(path,merged)
 if kind=="invoice" and provider=="local":confirm_number(path,merged,refs,pages)
 return {"form":"official" if official else None,"items":lines,"changes":changes,"photo":photo,"file":path.name,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"kind":kind,"fields":merged,"references":refs,"pages":pages,"seconds":round(time.perf_counter()-start,3)}
def invoice_record(d):
 f=d["fields"]
 clean=lambda k:f.get(k) if not f.get(k+"_ambiguous") else None
 return {"file":d["file"],"supplier":str(f.get("supplier","")).strip(),"tin":tax_id(clean("seller_tin")),"number":clean("invoice_id"),"amount":Decimal(f["amount"]) if clean("amount") else None,"currency":str(f.get("currency","")).upper(),"date":parse_date(f.get("date"))}
def earlier_record(row):
 from project_checks import number,as_date
 return {"file":PROJECT_FILE,"supplier":str(row.get("supplier") or "").strip(),"tin":tax_id(row.get("tin")),"number":str(row.get("number") or "").strip(),"amount":number(row.get("amount")),"currency":str(row.get("currency") or "").upper(),"date":as_date(row.get("date")),"where":str(row.get("where") or "").strip() or T("earlier request")}
def next_project(documents,project,today=None):
 """The bank's own file after this request is paid. The next request is then compared with this one."""
 import copy
 from datetime import date
 after=copy.deepcopy(project);request=next((d["fields"] for d in documents if d["kind"]=="request"),{})
 where=", ".join(x for x in (str(project.get("project_id") or request.get("project_id") or "").strip(),str(request.get("date") or "")) if x)
 rows=after.setdefault("earlier_invoices",[])
 for d in unique_invoices([d for d in documents if d["kind"]=="invoice"]):
  r=invoice_record(d);rows.append({"where":where,"supplier":r["supplier"],"tin":r["tin"],"number":r["number"],"amount":float(r["amount"]) if r["amount"] is not None else None,"currency":r["currency"],"date":r["date"].isoformat() if r["date"] else None})
 after["earlier_photos"]=(after.get("earlier_photos") or [])+[{"where":where,"date":d["photo"].get("taken"),"fingerprint":d["photo"]["fingerprint"]} for d in documents if d["kind"]=="photo"]
 added={r["name"]:r["now"] for r in check_materials(Report(),project,documents,today or date.today(),LIMITS)}
 for row in after.get("materials") or []:
  unit=standard_unit(row.get("unit"));now=added.get(str(row.get("material") or "").strip())
  if unit and now and row.get("used_before") is not None:row["used_before"]=float(Decimal(str(row["used_before"]))+now/unit[0])
 for row in after.get("budget") or []:
  if row.get("paid") is not None and row.get("request") is not None:row["paid"]=row["paid"]+row["request"]
  row["request"]=None
 asked=request.get("requested_amount")
 if asked and after.get("loan_left") is not None:after["loan_left"]=max(0,after["loan_left"]-float(asked))
 after["review_date"]=None
 return after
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
 BASIS={"tax_id":T("The STIR is the same"),"name":T("Matched by name only, because a STIR is missing")}
 def describe(kind,basis,a,b,sources,where=""):
  names=a["supplier"]+(" / "+b["supplier"] if b["supplier"] and b["supplier"]!=a["supplier"] else "")
  place=T(" It was already used in {where}.",where=where) if where else ""
  common=dict(supplier=a["supplier"],names=names,tin=a["tin"] or b["tin"] or "",number=a["number"],other_number=b["number"],amount=amount_text(a),where=where)
  if kind=="repeated_invoice":report.find(kind,T("Invoice {number} from {names} appears more than once. {basis}.{place} Verify whether this is a duplicate or a documented split.",number=a["number"],names=names,basis=BASIS[basis],place=place),sources,**common)
  elif kind=="possible_repeat":report.find(kind,T("{names}: invoices {number} and {other} have the same amount ({amount}) and close dates or numbers. {basis}.{place} They may be two real deliveries. Ask for proof of both.",names=names,number=a["number"],other=b["number"],amount=amount_text(a),basis=BASIS[basis],place=place),sources,**common)
  else:report.find(kind,T("Invoice {number} from {supplier} appears with two different tax IDs: {tin} and {other}. Check both numbers on the source pages.",number=a["number"],supplier=a["supplier"],tin=a["tin"],other=b["tin"]),sources,**{**common,"other_tin":b["tin"]})
 for i,(d1,a) in enumerate(records):
  for d2,b in records[i+1:]:
   hit=compare_invoices(a,b)
   if hit:describe(*hit,a,b,cite([d1,d2]))
   if a["tin"] and a["tin"]==b["tin"] and a["supplier"] and b["supplier"] and not names_alike(a["supplier"],b["supplier"]):
    add("tax_id_name_mismatch",T("STIR {tin} appears with two different names: {supplier} and {other}. Check which one is correct.",tin=a["tin"],supplier=a["supplier"],other=b["supplier"]),[d1,d2],tin=a["tin"],supplier=a["supplier"],other=b["supplier"])
 if len(invoices)<2:report.check(group,"Repeats in this request",PASSED if invoices else NOT_CHECKED,T("Only one invoice.") if invoices else T("No invoice was recognised."))
 else:
  hits=[f for f in findings if f["code"] in ("repeated_invoice","possible_repeat","tax_id_conflict")]
  unread=[d["file"] for d,r in records if not r["number"] or not (r["tin"] or r["supplier"])]
  report.check(group,"Repeats in this request",QUESTION if hits else NOT_CHECKED if unread else PASSED,T("{n} pair(s) to ask about.",n=len(hits)) if hits else T("Supplier or invoice number not read: {files}.",files=", ".join(unread)) if unread else T("{n} invoices compared with each other.",n=len(invoices)))
 earlier=[earlier_record(r) for r in project.get("earlier_invoices") or [] if str(r.get("number") or "").strip()]
 before=len(findings)
 for d,a in records:
  for old in earlier:
   hit=compare_invoices(a,old)
   if hit:describe(*hit,a,old,cite([d])+[{"file":PROJECT_FILE,"page":None,"where":T("earlier invoice {number}, {where}",number=old["number"],where=old["where"])}],where=old["where"])
 if not earlier or not invoices:report.check(group,"Repeats from earlier requests",NOT_CHECKED,T("No earlier invoices entered.") if not earlier else T("No invoice was recognised."))
 else:report.check(group,"Repeats from earlier requests",QUESTION if len(findings)>before else PASSED,T("Compared with {n} earlier invoice(s).",n=len(earlier)))
 bad=[d for d in documents if any(d["fields"].get(k+"_invalid") for k in PARTY_OF.values())]
 for d in bad:
  wrong=[d["fields"][k] for k in PARTY_OF.values() if d["fields"].get(k+"_invalid")]
  add("tax_id_invalid",T("A tax ID does not have 9 or 14 digits: {value}. Check it on the source page.",value=", ".join(wrong)),[d],value=", ".join(wrong))
 with_tin=sum(1 for _,r in records if r["tin"])
 name_clash=any(f["code"] in ("tax_id_name_mismatch","tax_id_conflict") for f in findings)
 report.check(group,"Supplier STIR",QUESTION if bad or name_clash else PASSED if invoices and with_tin==len(invoices) else NOT_CHECKED,T("Read on {n} of {total} invoice(s).{rest}",n=with_tin,total=len(invoices),rest="" if with_tin==len(invoices) else T(" Names are used for the rest.")))
 request_fields=requests[0]["fields"] if len(requests)==1 else {}
 allowed={tax_id(request_fields.get(k)) for k in ("borrower_tin","contractor_tin")}-{None}
 buyers=[(d,tax_id(d["fields"].get("buyer_tin"))) for d in invoices]
 if not allowed or not any(t for _,t in buyers):report.check(group,"Buyer on invoices",NOT_CHECKED,T("The buyer's STIR or the borrower's STIR is missing."))
 else:
  others=[(d,t) for d,t in buyers if t and t not in allowed];blank=[d["file"] for d,t in buyers if not t]
  for d,t in others:add("buyer_mismatch",T("The buyer on invoice {number} has STIR {tin}. This is neither the borrower nor the contractor in the request.",number=d["fields"].get("invoice_id",""),tin=t),[d],number=d["fields"].get("invoice_id",""),tin=t,buyer=d["fields"].get("buyer",""))
  report.check(group,"Buyer on invoices",QUESTION if others else NOT_CHECKED if blank else PASSED,T("{n} invoice(s) name another company.",n=len(others)) if others else T("Buyer STIR missing: {files}.",files=", ".join(blank)) if blank else T("Every buyer is the borrower or the contractor.{note}",note=T(" The official invoice form does not name the project.") if any(d.get("form")=="official" for d in invoices) else ""))
 # Document checks.
 group="Documents"
 for d in documents:
  required={"invoice":["project_id","invoice_id","date","supplier","amount","currency"],"request":["project_id","date","requested_amount","currency"],"work_report":["project_id","date","claimed_stage"],"expert_review":["review_id"]}.get(d["kind"],[])
  # The official form has no project ID. The buyer's STIR links it to the request, see "Buyer on invoices".
  if d.get("form")=="official":required=["invoice_id","date","supplier","seller_tin","buyer_tin","amount"]
  missing=[k for k in required if d["fields"].get(k) in (None,"") or d["fields"].get(k+"_ambiguous") or d["fields"].get(k+"_requires_review") or (k=="date" and d["fields"].get("date_unverified"))]
  if missing:add("missing_or_ambiguous",T("Verify extracted fields: {fields}",fields=missing),[d],fields=missing)
  if d["kind"]=="unknown":add("unclassified_document",T("Document type was not recognised. Human classification is required."),[d])
 if not requests:add("missing_request",T("No funding request was recognised. Add the request before comparing totals."),documents[:1])
 if len(requests)>1:add("multiple_requests",T("Multiple funding requests were supplied; choose one request for this review."),requests)
 if not invoices:add("missing_invoices",T("No supporting invoice was recognised."),requests[:1])
 projects={d["fields"].get("project_id") for d in documents if d["fields"].get("project_id")}
 if len(projects)>1:add("project_mismatch",T("The documents name different projects: {projects}",projects=", ".join(sorted(projects))),documents,projects=", ".join(sorted(projects)))
 unclear=[f for f in findings if f["code"] in ("missing_or_ambiguous","unclassified_document","project_mismatch","missing_request","multiple_requests","missing_invoices")]
 report.check(group,"Required details",QUESTION if unclear else PASSED,T("{n} item(s) to clear up.",n=len(unclear)) if unclear else T("{n} documents read.",n=len(documents)))
 currencies={d["fields"].get("currency","").upper() for d in invoices+requests if d["fields"].get("currency")}
 eligible=(len(requests)==1 and invoices and len(currencies)==1 and all(d["fields"].get("currency") and d["fields"].get("amount") is not None and not d["fields"].get("amount_ambiguous") for d in invoices) and requests[0]["fields"].get("requested_amount") is not None and not requests[0]["fields"].get("requested_amount_ambiguous"))
 total=None;requested=None
 if len(currencies)>1:add("currency_mismatch",T("Mixed currencies: totals were not compared. Supply a documented conversion."),invoices+requests)
 if eligible:
  total=sum(Decimal(d["fields"]["amount"]) for d in invoices);requested=Decimal(requests[0]["fields"]["requested_amount"])
  if any(Decimal(d["fields"]["amount"])<=0 for d in invoices):add("nonpositive_amount",T("A listed amount is zero or negative. Confirm credit-note treatment."),invoices)
  if total!=requested:add("total_mismatch",T("Requested {requested}; listed support {total}; difference {gap} {currency}. Partial financing may explain the difference; confirm it.",requested=f"{requested:,.2f}",total=f"{total:,.2f}",gap=f"{total-requested:,.2f}",currency=next(iter(currencies))),invoices+requests,requested=money(requested,next(iter(currencies))),listed=money(total,next(iter(currencies))))
  repeats=any(f["code"]=="repeated_invoice" for f in findings)
  report.check(group,"Invoices against the request",QUESTION if total!=requested or repeats else PASSED,T("The totals differ.") if total!=requested else T("The totals match only because a repeated invoice is counted.") if repeats else T("The totals match."))
 else:report.check(group,"Invoices against the request",NOT_CHECKED,T("An amount, a currency or the request is missing, or the currencies differ."))
 # Bank project file. It must belong to the same project before its numbers are used.
 file_id=str(project.get("project_id") or "").strip();ids={str(p).strip().upper() for p in projects}
 if file_id and ids and file_id.upper() not in ids:
  report.find("project_file_mismatch",T("The bank project file is for {file_id}, but the documents name {projects}. Status and budget were not checked.",file_id=file_id,projects=", ".join(sorted(projects))),[{"file":PROJECT_FILE,"page":None,"where":T("project ID")}])
  project={}
 usable={k:v for k,v in request_fields.items() if not request_fields.get(k+"_ambiguous") and not request_fields.get(k+"_invalid")}
 check_status(report,project.get("record"),usable,today,limits)
 check_contractor(report,project,usable,today,limits)
 check_budget(report,project,usable,today,limits)
 expert_review.check_review(report,project,documents,usable,today,limits)
 check_materials(report,project,documents,today,limits)
 evidence.check_files(report,project,documents,{"day":parse_date(usable.get("date"))},today,limits)
 return {"findings":findings,"checks":report.checks,"review_date":today.isoformat(),"invoice_count":len(invoices),"requested_amount":str(requested) if requested is not None else None,"listed_total":str(total) if total is not None else None,"currency":next(iter(currencies)) if len(currencies)==1 else None,"method":"Fields read by label, or by position on the official invoice form; local pretrained OCR when needed, exact Decimal arithmetic and explicit rules.","limits":["Synthetic test examples do not establish performance on bank records.","A discrepancy requires clarification; it is not proof of fraud.","Amounts must be checked against source pages before a funding decision.","Project status and budget come from the bank's own file. The app does not look them up.","The rating and the bad-faith register describe the company, not this building.","Exchange prices are one week of public deals. Small purchases and delivery can cost more.","A photo match, a crop or a changed file can have an honest reason.","No construction percentage, structural safety or payment approval is inferred."],"documents":documents}
