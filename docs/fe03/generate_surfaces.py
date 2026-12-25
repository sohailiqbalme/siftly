#!/usr/bin/env python3
"""Generate workspace surface manifest + i18n entries for FE-03.
Surfaces are interface definitions only: no data values, no demo content.
Each entry: id, slug, family, kind, access, en title, ur title, en purpose,
ur purpose, field label keys, column label keys, primary action label key.
"""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]

LABELS = {  # key: (en, ur)
 "market":("Market","بازار"),"period":("Period","مدت"),"date":("Date","تاریخ"),
 "search":("Search","تلاش"),"sector":("Sector","شعبہ"),"company":("Company","کمپنی"),
 "currency":("Currency","کرنسی"),"status":("Status","حالت"),"name":("Name","نام"),
 "value":("Value","قدر"),"change":("Change","تبدیلی"),"source":("Source","ماخذ"),
 "updated":("Last updated","آخری تازہ کاری"),"action":("Action","عمل"),
 "metric":("Measure","پیمانہ"),"minimum":("Minimum","کم از کم"),"maximum":("Maximum","زیادہ سے زیادہ"),
 "rule":("Rule","اصول"),"result":("Result","نتیجہ"),"count":("Count","تعداد"),
 "yield":("Dividend yield","منافع کی شرح"),"history":("History","تاریخچہ"),
 "assumption":("Assumption","مفروضہ"),"scenario":("Scenario","منظرنامہ"),
 "document":("Document","دستاویز"),"question":("Question","سوال"),
 "note":("Note","نوٹ"),"title":("Title","عنوان"),"type":("Type","قسم"),
 "frequency":("Frequency","تکرار"),"channel":("Channel","ذریعہ"),
 "event":("Event","واقعہ"),"exposure":("Exposure","اثر پذیری"),
 "dependency":("Dependency","انحصار"),"evidence":("Evidence","ثبوت"),
 "version":("Version","نسخہ"),"section":("Section","حصہ"),
 "holding":("Holding","حصص"),"quantity":("Quantity","مقدار"),
 "cost":("Cost basis","لاگت"),"allocation":("Allocation","تقسیم"),
 "benchmark":("Benchmark","موازنہ معیار"),"range":("Range","حد"),
 "role":("Role","کردار"),"permission":("Permission","اجازت"),
 "reviewer":("Reviewer","جائزہ لینے والا"),"decision":("Decision","فیصلہ"),
 "actor":("Actor","عمل کرنے والا"),"setting":("Setting","ترتیب"),
 "provider":("Provider","فراہم کنندہ"),"latency":("Response time","جواب کا وقت"),
 "job":("Job","کام"),"stage":("Stage","مرحلہ"),"field":("Field","خانہ"),
 "formula":("Formula","فارمولا"),"input":("Input","ان پٹ"),"output":("Output","آؤٹ پٹ"),
 "claim":("Claim","دعویٰ"),"run":("Run","چلائیں"),"severity":("Severity","شدت"),
 "plan":("Plan","منصوبہ"),"invoice":("Invoice","بل"),"organization":("Organization","تنظیم"),
 "member":("Member","رکن"),"usage":("Usage","استعمال"),"limit":("Limit","حد"),
 "expiry":("Expiry","میعاد ختم"),"license":("Licence","لائسنس"),
 "email":("Email","ای میل"),"message":("Message","پیغام"),"topic":("Topic","موضوع"),
 "filter":("Filter","فلٹر"),"sort":("Sort by","ترتیب"),"view":("View","منظر"),
 "horizon":("Time horizon","مدت"),"universe":("Eligible companies","اہل کمپنیاں"),
 "classification":("Classification","درجہ بندی"),"coverage":("Coverage","کوریج"),
 "weight":("Weight","وزن"),"volume":("Volume","حجم"),"price":("Price","قیمت"),
 "dividend":("Dividend","منافع"),"holiday":("Holiday","چھٹی"),
 "ownership":("Ownership","ملکیت"),"leadership":("Leadership","قیادت"),
 "summary":("Summary","خلاصہ"),"alert":("Alert","انتباہ"),
 "snapshot":("Saved copy","محفوظ نقل"),"comparison":("Comparison","موازنہ"),
 "report":("Report","رپورٹ"),"portfolio":("Portfolio","پورٹ فولیو"),
 "risk":("Risk","خطرہ"),"performance":("Performance","کارکردگی"),
 "audit":("Audit record","آڈٹ ریکارڈ"),"backup":("Backup","بیک اپ"),
 "health":("Health","صحت"),"log":("Log entry","لاگ اندراج"),
 "check":("Check","جانچ"),"connection":("Connection","رابطہ"),
 "save":("Save","محفوظ کریں"),"submit":("Submit","جمع کریں"),
 "create":("Create","بنائیں"),"apply":("Apply","لاگو کریں"),
 "calculate":("Calculate","حساب کریں"),"download":("Download","ڈاؤن لوڈ"),
 "review":("Review","جائزہ لیں"),"publish":("Publish","شائع کریں"),
 "invite":("Invite","دعوت دیں"),"connect":("Connect","جوڑیں"),
 "send":("Send","بھیجیں"),"ask":("Ask","پوچھیں"),"export":("Export","برآمد کریں"),
 "restore":("Restore","بحال کریں"),"verify":("Verify","تصدیق کریں"),
 "open":("Open","کھولیں"),"compare":("Compare","موازنہ کریں"),
}
# id, slug, family, kind, access(public|user|admin), en, ur, purpose_en, purpose_ur, fields, columns, primary
S = []
def add(*a): S.append(a)
add("07","contact-support","public","form","public","Contact and support","رابطہ اور مدد","Ask for help with your account or research. Your message is only sent when the support service is connected.","اپنے اکاؤنٹ یا تحقیق کے لیے مدد مانگیں۔ پیغام صرف اس وقت بھیجا جائے گا جب مدد کی سروس جڑی ہو۔",["topic","email","message"],["topic","status","date"],"send")
add("19","dashboard","home","home","user","Your research home","آپ کی تحقیق کا مرکزی صفحہ","Start from company search, your watchlist, and the research tools that are available today.","کمپنی تلاش، اپنی نگرانی فہرست اور دستیاب تحقیقی اوزار سے آغاز کریں۔",["search"],["company","status","updated"],"open")
add("20","personalized-feed","home","feed","user","Updates for you","آپ کے لیے تازہ کاریاں","Filter updates for companies you follow. Nothing is shown until a connected update service returns it.","جن کمپنیوں کی آپ نگرانی کرتے ہیں ان کی تازہ کاریاں چھانٹیں۔",["company","event","date"],["company","event","date","source"],"apply")
add("21","recent-activity","home","table","user","Recent activity","حالیہ سرگرمی","Reopen your recent research activity when account history is connected.","اکاؤنٹ تاریخ جڑنے پر اپنی حالیہ تحقیقی سرگرمی دوبارہ کھولیں۔",["type","date"],["type","company","date","action"],"open")
add("22","what-changed","home","compare","user","What changed","کیا بدلا","Compare a saved copy with current figures, with dates on every difference.","محفوظ نقل کا موجودہ اعداد سے موازنہ کریں، ہر فرق پر تاریخ کے ساتھ۔",["snapshot","company"],["field","value","change","date"],"compare")
add("23","notifications","home","feed","user","Notifications","اطلاعات","Filter unread updates and open the linked research context.","نہ پڑھی گئی تازہ کاریاں چھانٹیں اور متعلقہ تحقیق کھولیں۔",["status","type"],["event","company","date","status"],"open")
add("25","psx-overview","markets","market","public","Pakistan market overview","پاکستان مارکیٹ کا جائزہ","Pakistan exchange coverage, benchmarks and sectors appear here only from an authorised Pakistan data source.","پاکستان ایکسچینج کی کوریج صرف مجاز پاکستانی ڈیٹا ماخذ سے یہاں آئے گی۔",["market","date"],["company","sector","status","updated"],"open")
for i,slug,en,ur,pur,f,c in [
 ("27","indices","Indices","اشاریے","Filter market benchmarks and compare periods with their basket definitions.",["market","horizon"],["name","market","change","updated"]),
 ("28","index-details","Index details","اشاریے کی تفصیل","Inspect constituents, methodology and effective dates for one benchmark.",["search","date"],["company","weight","sector","date"]),
 ("29","sector-overview","Sector overview","شعبوں کا جائزہ","Browse sectors and how many issuers each one covers.",["market","search"],["sector","count","coverage","updated"]),
 ("30","sector-analysis","Sector analysis","شعبے کا تجزیہ","Compare sector returns, weighting, coverage and representative peers.",["sector","horizon"],["sector","change","weight","coverage"]),
 ("31","market-heatmap","Market heatmap","مارکیٹ ہیٹ میپ","See sector movement as a map or the same information as an accessible table.",["market","sector","view"],["company","sector","change","value"]),
 ("32","movers","Movers","سب سے زیادہ حرکت","Switch between gainers and losers for a period and eligible universe.",["period","universe","sort"],["company","price","change","volume"]),
 ("33","most-active","Most active","سب سے زیادہ فعال","Rank activity by volume or traded value, with units shown.",["sort","date"],["company","volume","value","currency"]),
 ("34","market-calendar","Market calendar","مارکیٹ کیلنڈر","Navigate trading sessions, earnings, dividends and holidays by month.",["market","event"],["date","event","company","status"])]:
    add(i,slug,"markets","market","public",en,ur,pur,"یہ معلومات صرف جڑی ہوئی مارکیٹ سروس سے آئے گی؛ کوئی اندازہ نہیں دکھایا جائے گا۔",f,c,"apply")
for i,slug,en,ur,pur,f,c,p in [
 ("37","screener","Company screener","کمپنی تلاش کا فلٹر","Apply financial filters and see how many companies remain eligible.",["metric","minimum","maximum","sector"],["company","metric","value","sector"],"apply"),
 ("38","advanced-screener","Advanced screener","جدید فلٹر","Build grouped conditions, validate ranges and inspect exclusions.",["rule","metric","minimum","maximum"],["company","result","coverage","action"],"apply"),
 ("39","saved-screens","Saved screens","محفوظ فلٹرز","Name, duplicate, rename, reopen and delete your filter definitions.",["name","search"],["name","count","updated","action"],"create"),
 ("40","screener-results","Screener results","فلٹر کے نتائج","Manage columns and compare selected issuers from the result set.",["sort","sector"],["company","sector","metric","value"],"compare"),
 ("41","shariah-screen","Shariah screen","شرعی فلٹر","See classification source, screening date, and eligible, unknown or outdated status.",["classification","date","status"],["company","classification","source","date"],"apply"),
 ("42","dividend-discovery","Dividend discovery","منافع تلاش","Filter by dividend history, yield and dates, with coverage caveats.",["yield","history","date"],["company","dividend","yield","date"],"apply")]:
    add(i,slug,"discovery","screener","user",en,ur,pur,"فلٹر بنائیں اور جانچیں؛ نتائج صرف جڑی ہوئی سروس سے آئیں گے۔",f,c,p)
add("54","valuation","company","detail","user","Valuation","قدر کا اندازہ","Compare provided estimates, assumptions, ranges and limitations. No value is calculated in your browser.","فراہم کردہ اندازے، مفروضے اور حدود دیکھیں۔ براؤزر میں کوئی قدر نہیں گنی جاتی۔",["assumption","range","date"],["metric","value","range","source"],"compare")
add("55","dividend-analysis","company","detail","user","Dividend analysis","منافع کا تجزیہ","Inspect dividend history, payout basis, ex-date and payment date.","منافع کی تاریخ، ادائیگی کی بنیاد اور تاریخیں دیکھیں۔",["history","date"],["dividend","date","value","source"],"open")
add("58","price-volume","company","chart","user","Price and volume","قیمت اور حجم","Inspect price points, range, adjustment basis and the same data as a table.","قیمت کے نقاط، حد اور وہی ڈیٹا جدول میں دیکھیں۔",["range","date"],["date","price","volume","currency"],"apply")
add("59","news-announcements","company","feed","user","News and announcements","خبریں اور اعلانات","Filter by issuer, source and date, keeping filings separate from commentary.","جاری کنندہ، ماخذ اور تاریخ سے چھانٹیں؛ فائلنگز تبصرے سے الگ رہیں گی۔",["company","source","date","type"],["event","source","date","type"],"apply")
add("61","governance","company","detail","user","Governance","انتظامیہ","Browse leadership, changes and governance disclosures with dates.","قیادت، تبدیلیاں اور انتظامی انکشافات تاریخ کے ساتھ دیکھیں۔",["leadership","date"],["name","role","date","source"],"open")
add("62","ownership","company","detail","user","Ownership","ملکیت","See dated ownership distribution and changes, including what is missing.","تاریخ سمیت ملکیت کی تقسیم اور تبدیلیاں دیکھیں۔",["date","ownership"],["name","ownership","change","date"],"open")
add("63","research-summary","company","form","user","Research summary","تحقیقی خلاصہ","Collect findings, caveats and sources into a draft. It is saved only through a connected service.","نتائج، احتیاطیں اور ماخذ مسودے میں جمع کریں۔",["title","summary","evidence"],["section","evidence","status"],"save")
add("65","document-viewer","evidence","viewer","user","Document viewer","دستاویز دیکھیں","Search, zoom and move through pages of an authorised document, then return to the figure.","مجاز دستاویز میں تلاش، زوم اور صفحات دیکھیں۔",["document","search"],["document","source","date","status"],"open")
add("71","historical-snapshots","evidence","compare","user","Historical saved copies","پرانی محفوظ نقلیں","Open existing saved versions by date. Missing versions are never recreated from current values.","تاریخ کے مطابق پرانی محفوظ نقلیں کھولیں۔",["snapshot","date","version"],["snapshot","date","version","action"],"open")
for i,slug,en,ur,pur,f,c in [
 ("76","exposure-map","What affects this company","اس کمپنی پر کیا اثر ڈالتا ہے","Navigate issuer, dependency, event and source as a graph or an equivalent list.",["company","dependency","view"],["dependency","event","evidence","status"]),
 ("77","sector-exposure","Sector exposure","شعبے کی اثر پذیری","Compare sector dependencies and the companies they affect.",["sector","dependency"],["sector","dependency","count","evidence"]),
 ("78","interest-sensitivity","Interest-rate sensitivity","شرح سود کی حساسیت","Inspect the rate baseline, exposure evidence and any modelled change.",["assumption","date"],["metric","value","evidence","status"]),
 ("79","currency-exposure","Currency exposure","کرنسی کی اثر پذیری","Switch currency pairs and inspect supported revenue or cost links.",["currency","company"],["currency","exposure","evidence","date"]),
 ("80","commodity-exposure","Commodity exposure","اجناس کی اثر پذیری","Select inputs and trace cost dependencies to their evidence.",["dependency","company"],["dependency","exposure","evidence","status"]),
 ("81","policy-developments","Policy developments","پالیسی پیش رفت","Distinguish a proposal, an announcement and an effective date.",["event","status","date"],["event","status","date","source"]),
 ("82","market-move-explainer","Why the market moved","مارکیٹ کیوں حرکت کر گئی","Compare price, benchmark and prior events, with uncertainty stated.",["company","benchmark","date"],["event","change","evidence","status"]),
 ("83","scenario-calculator","Scenario calculator","منظرنامہ کیلکولیٹر","Enter supported assumptions. Results come only from a connected scenario service.",["assumption","value"],["assumption","value","status"]),
 ("84","scenario-results","Scenario results","منظرنامے کے نتائج","Compare baseline and output and inspect every assumption.",["scenario","comparison"],["metric","value","change","assumption"])]:
    add(i,slug,"exposure","exposure","user",en,ur,pur,"اثر صرف ثبوت کے ساتھ دکھایا جائے گا؛ کوئی اندازہ نہیں لگایا جائے گا۔",f,c,"calculate" if i in("83",) else "open")
add("89","saved-comparisons","comparison","personal","user","Saved comparisons","محفوظ موازنے","Save, rename, reopen, duplicate and delete dated comparisons.","تاریخ سمیت موازنے محفوظ کریں، نام بدلیں اور دوبارہ کھولیں۔",["name","search"],["name","company","date","action"],"create")
add("93","document-chat","assistant","chat","user","Ask about a document","دستاویز کے بارے میں پوچھیں","Select filings, ask supported questions and open exact excerpts.","فائلنگ منتخب کریں، سوال پوچھیں اور اصل اقتباس کھولیں۔",["document","question"],["document","source","date"],"ask")
for i,slug,en,ur,pur,f,c,p in [
 ("106","reports","Reports","رپورٹس","Filter draft, completed and failed reports.",["status","search"],["report","company","status","updated"],"create"),
 ("107","report-builder","Report builder","رپورٹ بنائیں","Select issuer, date, scope and evidence policy for a report.",["company","date","evidence"],["section","status","evidence"],"create"),
 ("108","report-customization","Report sections","رپورٹ کے حصے","Reorder sections and choose display options for your draft.",["section","view"],["section","status","action"],"save"),
 ("109","report-preview","Report preview","رپورٹ کا پیش منظر","Inspect print pagination, charts, tables and references.",["report","view"],["section","evidence","status"],"open"),
 ("110","saved-reports","Saved reports","محفوظ رپورٹس","Reopen, duplicate, rename and compare report versions.",["name","version"],["report","version","updated","action"],"open"),
 ("111","report-evidence","Report evidence","رپورٹ کے ثبوت","Jump between claims and their numbered supporting records.",["claim","evidence"],["claim","evidence","source"],"open")]:
    add(i,slug,"reports","report","user",en,ur,pur,"مسودہ یہاں تیار کریں؛ محفوظ کرنا صرف جڑی ہوئی سروس سے ہوگا۔",f,c,p)
for i,slug,en,ur,pur,f,c,p in [
 ("113","portfolio","Learning portfolio","تعلیمی پورٹ فولیو","Your own educational portfolio records, with nothing seeded for you.",["portfolio","date"],["holding","value","allocation","updated"],"create"),
 ("114","holdings","Holdings","حصص کی فہرست","Inspect positions, cost basis and stale valuations.",["search","sort"],["company","quantity","cost","value"],"open"),
 ("115","transactions","Transactions","لین دین","Manage genuine records you enter yourself. No broker execution happens here.",["company","quantity","cost","date"],["company","type","quantity","date"],"create"),
 ("116","portfolio-performance","Portfolio performance","پورٹ فولیو کارکردگی","Select a benchmark and range, with return basis and coverage stated.",["benchmark","range"],["period","performance","benchmark","coverage"],"compare"),
 ("117","allocation","Allocation","تقسیم","Explore sector, asset and currency breakdowns of your records.",["sector","currency"],["sector","allocation","value","currency"],"open"),
 ("118","portfolio-risk","Portfolio risk","پورٹ فولیو خطرہ","Inspect concentration, exposure and missing-input warnings.",["risk","exposure"],["holding","allocation","risk","status"],"review")]:
    add(i,slug,"portfolio","portfolio","user",en,ur,pur,"صرف آپ کے درج کردہ ریکارڈ؛ کوئی فرضی سرمایہ نہیں دکھایا جائے گا۔",f,c,p)
for i,slug,en,ur,pur,f,c,p in [
 ("101","bookmarks","Bookmarks","نشانیاں","Save and organise companies, filings, measures and excerpts.",["title","type","search"],["title","type","date","action"],"create"),
 ("102","notes","Notes","نوٹس","Write private notes. Unsaved writing is labelled until a connected service stores it.",["title","note"],["title","updated","status"],"save"),
 ("103","saved-snapshots","Saved research copies","محفوظ تحقیقی نقلیں","Save dated research with source versions and restore it later.",["snapshot","date"],["snapshot","company","date","version"],"restore"),
 ("104","change-history","Change history","تبدیلیوں کی تاریخ","View field-level changes with their original evidence.",["field","date"],["field","change","evidence","date"],"open"),
 ("105","alerts","Alerts","انتباہات","Manage supported alerts and see their actual delivery state.",["alert","event","frequency"],["alert","company","frequency","status"],"create")]:
    add(i,slug,"personal","personal","user",en,ur,pur,"یہ کام یہاں تیار کریں؛ محفوظ ہونا صرف جڑی ہوئی سروس سے ثابت ہوگا۔",f,c,p)
add("129","notification-settings","settings","form","user","Notification settings","اطلاعات کی ترتیبات","Choose channels, digest and quiet hours. Choices apply only when saved by a connected service.","ذرائع، خلاصہ اور خاموش اوقات منتخب کریں۔",["channel","event","frequency"],["channel","event","frequency","status"],"save")
for i,slug,en,ur,pur,f,c,p in [
 ("ADM-03","admin-roles","Roles and permissions","کردار اور اجازتیں","Read actual permission assignments and guard any permitted change.",["role","search"],["role","permission","count","status"],"review"),
 ("ADM-04","admin-companies","Companies administration","کمپنیوں کا انتظام","Edit supported company details and validate duplicate identifiers.",["company","search","status"],["company","sector","status","updated"],"save"),
 ("ADM-05","admin-markets","Markets administration","بازاروں کا انتظام","Configure market calendars, currencies and coverage scope.",["market","currency"],["market","currency","coverage","status"],"save"),
 ("ADM-07","admin-documents","Documents administration","دستاویزات کا انتظام","Review document details, versions and authorised viewing.",["document","status","date"],["document","version","status","source"],"review"),
 ("ADM-08","admin-review-queue","Review queue","جائزہ قطار","Work through actual pending reviews with existing decision controls.",["status","reviewer","type"],["document","type","reviewer","status"],"review"),
 ("ADM-09","admin-reconciliation","Reconciliation","مطابقت","Compare conflicting values, record a decision and inspect the audit entry.",["company","field"],["field","value","decision","audit"],"review"),
 ("ADM-10","admin-events","Events administration","واقعات کا انتظام","Review authorised events, dates and release state.",["event","status","date"],["event","date","status","source"],"review"),
 ("ADM-11","admin-exposures","Exposure review","اثر پذیری کا جائزہ","Link company dependencies to evidence and review validity dates.",["company","dependency"],["dependency","evidence","expiry","status"],"review"),
 ("ADM-12","admin-knowledge-base","Knowledge base","علمی ذخیرہ","Edit glossary drafts and preview translations and revisions.",["title","search","version"],["title","version","status","updated"],"save"),
 ("ADM-13","admin-audit-log","Audit log","آڈٹ لاگ","Filter by actor, action and time, with private details redacted.",["actor","action","date"],["actor","action","date","audit"],"open"),
 ("ADM-14","admin-system-settings","System settings","نظام کی ترتیبات","Validate configuration changes and see a confirmation difference first.",["setting","search"],["setting","value","status","updated"],"save"),
 ("ADM-15","admin-backup-recovery","Backup and recovery","بیک اپ اور بحالی","See authorised backup status and documented recovery access. Restore is never run from here.",["backup","date"],["backup","date","status","action"],"open")]:
    add(i,slug,"admin","admin","admin",en,ur,pur,"یہ محدود انتظامی منظر ہے؛ کوئی تبدیلی جڑی ہوئی سروس کے بغیر لاگو نہیں ہوگی۔",f,c,p)
for i,slug,en,ur,pur,f,c in [
 ("DEV-02","ops-data-explorer","Data explorer","ڈیٹا دیکھیں","Read permitted records through constrained, read-only views.",["search","type"],["field","value","source","updated"]),
 ("DEV-03","ops-api-console","Service console","سروس کنسول","Inspect documented read operations with private values redacted.",["search","status"],["name","status","latency","updated"]),
 ("DEV-04","ops-provider-monitor","Provider monitor","فراہم کنندہ نگرانی","Check availability, response time and last successful refresh.",["provider","status"],["provider","status","latency","updated"]),
 ("DEV-05","ops-ingestion-monitor","Document intake monitor","دستاویز آمد نگرانی","Read actual job stages and permitted recovery information.",["job","stage","status"],["job","stage","status","updated"]),
 ("DEV-06","ops-extraction-inspector","Extraction inspector","استخراج جانچ","Compare source page, extracted text and the selected value.",["document","field"],["field","value","source","status"]),
 ("DEV-07","ops-normalization-inspector","Normalisation inspector","معیاری صورت جانچ","Inspect currency, scale, sign, period and mapping decisions.",["field","currency","period"],["field","value","currency","period"]),
 ("DEV-08","ops-calculation-tester","Calculation review","حساب کا جائزہ","Inspect formula details and returned results. Test inputs stay in test tooling.",["formula","company"],["formula","input","output","version"]),
 ("DEV-09","ops-risk-tester","Risk review","خطرے کا جائزہ","Inspect risk inputs and what happens when a factor is missing.",["company","risk"],["risk","input","status","evidence"]),
 ("DEV-10","ops-peer-tester","Peer cohort review","ہم مرتبہ گروہ جائزہ","Inspect the eligible universe, exclusions and expected cohort.",["company","sector"],["company","result","coverage","status"]),
 ("DEV-11","ops-evidence-pipeline","Evidence pipeline","ثبوت کا سلسلہ","Trace a claim from document through versioned evidence.",["claim","document"],["claim","evidence","version","status"]),
 ("DEV-12","ops-snapshot-inspector","Saved-copy inspector","محفوظ نقل جانچ","Compare frozen values with later revisions.",["snapshot","date"],["field","value","change","version"]),
 ("DEV-13","ops-retrieval-inspector","Retrieval review","تلاش نتائج جائزہ","See authorised retrieval diagnostics without private questions.",["search","status"],["result","source","status","date"]),
 ("DEV-14","ops-decision-gate","Answer decision review","جواب فیصلہ جائزہ","Display verification outcomes and their documented reasons.",["status","date"],["claim","result","evidence","status"]),
 ("DEV-15","ops-claim-verifier","Claim verification review","دعویٰ تصدیق جائزہ","Review supported and withheld claims with safe explanations.",["claim","status"],["claim","result","evidence","status"]),
 ("DEV-16","ops-scenario-tester","Scenario review","منظرنامہ جائزہ","Inspect validated assumptions and returned results.",["scenario","assumption"],["assumption","value","result","status"]),
 ("DEV-17","ops-benchmarks","Evaluation runs","جانچ کے نتائج","See genuine published evaluation runs, method and denominators.",["run","date"],["run","result","count","date"]),
 ("DEV-18","ops-automated-tests","Automated test evidence","خودکار جانچ ثبوت","See authorised test evidence, redacted failures and dates.",["run","status"],["run","result","count","date"]),
 ("DEV-19","ops-application-logs","Application logs","ایپلیکیشن لاگز","Filter sanitised events by severity and reference.",["severity","date","search"],["log","severity","date","status"])]:
    add(i,slug,"operations","dev","admin",en,ur,pur,"یہ محدود عملی منظر ہے؛ صرف مجاز اور صاف شدہ معلومات دکھائی جائیں گی۔",f,c,"open")
add("DEV-20","release-checks","operations","dev","admin","Release checks","اجراء جانچ","A restricted readiness checklist with genuine results and missing-evidence counts. Nothing here changes release status.","محدود تیاری فہرست اصل نتائج اور گمشدہ ثبوت کی تعداد کے ساتھ۔",["check","status"],["check","result","evidence","date"],"review")
add("SYS-15","offline-recovery","system","recovery","public","Connection recovery","رابطہ بحالی","Reconnect, retry safely and keep unsent writing in this tab until you choose what to do.","دوبارہ جڑیں، محفوظ طریقے سے کوشش کریں اور غیر بھیجی تحریر اسی ٹیب میں رکھیں۔",["connection","note"],["connection","status","action"],"connect")
for i,slug,en,ur,pur,f,c,p in [
 ("FUT-01","pricing","Plans and pricing","منصوبے اور قیمتیں","Approved published plans only. No price is shown until one is published.",["plan","period"],["plan","value","period","status"],"open"),
 ("FUT-02","billing","Billing","بلنگ","Read authorised invoices and permitted downloads. No charge is made here.",["invoice","date","status"],["invoice","value","date","status"],"download"),
 ("FUT-03","broker-partnership","Broker partnership","بروکر شراکت","Use the documented partnership contact route and see genuine submitted status.",["organization","email","message"],["organization","status","date"],"send"),
 ("FUT-04","institutional-dashboard","Institutional research","ادارہ جاتی تحقیق","Your organisation's authorised research scope in one place.",["organization","search"],["company","report","status","updated"],"open"),
 ("FUT-05","organization-management","Organisation management","تنظیم کا انتظام","Membership and roles under existing organisation contracts.",["organization","member","role"],["member","role","status","action"],"invite"),
 ("FUT-06","team-research","Team research","ٹیم تحقیق","Assign research, comment and review activity with your team.",["member","status","date"],["report","member","status","updated"],"create"),
 ("FUT-07","shared-reports","Shared reports","مشترکہ رپورٹس","Sharing scope, expiry and authorised revocation for each report.",["report","expiry","status"],["report","expiry","status","action"],"open"),
 ("FUT-09","api-documentation","Developer documentation","ڈویلپر دستاویزات","Approved developer documentation in its restricted workspace.",["search","version"],["title","version","updated"],"open"),
 ("FUT-10","api-keys","API key management","API کلید انتظام","Authorised credential details only. Keys are never shown in full here.",["name","status","expiry"],["name","status","expiry","action"],"create"),
 ("FUT-11","data-licensing","Data licensing","ڈیٹا لائسنس","Allowed uses, expiry and restricted dataset states.",["license","status"],["license","expiry","status","coverage"],"open"),
 ("FUT-12","international-markets","International markets","بین الاقوامی بازار","Supported exchanges, locales and coverage, as actually available.",["market","search"],["market","currency","coverage","status"],"open"),
 ("FUT-13","advanced-portfolio","Advanced portfolio","جدید پورٹ فولیو","Attribution, scenarios and exposure drill-down for authorised records.",["portfolio","scenario"],["holding","performance","exposure","status"],"compare"),
 ("FUT-14","collaborative-research","Collaborative research","مشترکہ تحقیق","Annotations, revision conflicts and review history.",["report","member","status"],["report","member","status","updated"],"review"),
 ("FUT-15","enterprise-usage","Enterprise usage","ادارہ جاتی استعمال","Permitted usage summaries, real limits and supported downloads.",["usage","period"],["usage","limit","period","status"],"download")]:
    add(i,slug,"commercial","commercial","admin",en,ur,pur,"یہ محدود تجارتی منظر ہے؛ منظور شدہ معلومات کے بغیر کوئی قدر نہیں دکھائی جائے گی۔",f,c,p)

COMMON_EN = {
 "directoryTitle":"Research tools","directoryIntro":"Every workspace in one place. Tools that need a connected service say so plainly and never invent figures.",
 "unavailableTitle":"This service is not connected yet","unavailableBody":"The page, controls and checks work. Live information and saving will appear here when the supporting service is connected. Nothing has been invented to fill the space.",
 "emptyTitle":"Nothing to show yet","emptyBody":"No records were returned for these choices. Change a filter or come back when the service is connected.",
 "primaryGated":"This action needs the connected service, so it stays unavailable for now.",
 "reset":"Reset choices","back":"Back to research tools","related":"Related tools",
 "accessDeniedTitle":"You do not have access to this workspace","accessDeniedBody":"This area is limited to authorised operators. Your own research tools remain available.",
 "signInTitle":"Sign in to use this workspace","signInBody":"This tool holds your own research, so it needs your account.",
 "signIn":"Sign in","required":"This field is needed.","invalidRange":"Minimum must not be greater than maximum.",
 "unsaved":"Unsaved changes in this tab only. They are not stored anywhere yet.",
 "discard":"Discard changes","keepEditing":"Keep editing","dirtyTitle":"Leave with unsaved changes?",
 "appliedLocally":"Choices updated on this page. No service was called and no figures were created.",
 "addRule":"Add rule","removeRule":"Remove rule","moveUp":"Move up","moveDown":"Move down",
 "graphView":"Graph view","listView":"List view","tableView":"Table view","mapView":"Map view",
 "previousMonth":"Previous month","nextMonth":"Next month","online":"You are back online.","offline":"You are offline.",
 "retryConnection":"Check connection again","copyMessage":"Copy message","copied":"Copied. Paste it into your usual support channel.",
 "watchlistHeading":"Your watchlist","watchlistEmpty":"Your watchlist is empty. Add companies from search or the directory.",
 "openCompany":"Open company","browseCompanies":"Browse companies","searchCompanies":"Search companies",
 "columnsNote":"Columns shown","gainers":"Gainers","losers":"Losers","standalone":"Standalone quarter","cumulative":"Year to date",
 "filters":"Choices","results":"Results","details":"Details","nextStep":"What you can do now",
 "nextStepBody":"Use the working tools linked below, or return when this service is connected.",
 "fields":LABELS and {k:v[0] for k,v in LABELS.items()},
 "families":{"public":"Public","home":"Your research","markets":"Markets","discovery":"Discovery","company":"Company research","evidence":"Evidence","exposure":"What affects companies","comparison":"Comparison","assistant":"Assistant","personal":"Personal research","reports":"Reports","portfolio":"Learning portfolio","settings":"Settings","admin":"Administration","operations":"Operations","system":"Connection","commercial":"Commercial"},
 "surfaces":{s[1]:{"title":s[5],"purpose":s[7]} for s in S},
}
COMMON_UR = {
 "directoryTitle":"تحقیقی اوزار","directoryIntro":"تمام ورک اسپیس ایک جگہ۔ جن اوزاروں کو جڑی سروس چاہیے وہ صاف بتاتے ہیں اور اعداد نہیں گھڑتے۔",
 "unavailableTitle":"یہ سروس ابھی جڑی نہیں","unavailableBody":"صفحہ، کنٹرول اور جانچ کام کرتے ہیں۔ اصل معلومات اور محفوظ کرنا سروس جڑنے پر یہاں آئے گا۔ جگہ بھرنے کے لیے کچھ نہیں گھڑا گیا۔",
 "emptyTitle":"ابھی دکھانے کو کچھ نہیں","emptyBody":"ان انتخابوں کے لیے کوئی ریکارڈ نہیں آیا۔ فلٹر بدلیں یا سروس جڑنے پر واپس آئیں۔",
 "primaryGated":"اس عمل کے لیے جڑی سروس چاہیے، اس لیے یہ ابھی دستیاب نہیں۔",
 "reset":"انتخاب صاف کریں","back":"تحقیقی اوزار پر واپس","related":"متعلقہ اوزار",
 "accessDeniedTitle":"آپ کو اس ورک اسپیس تک رسائی نہیں","accessDeniedBody":"یہ جگہ مجاز منتظمین تک محدود ہے۔ آپ کے اپنے تحقیقی اوزار دستیاب ہیں۔",
 "signInTitle":"اس ورک اسپیس کے لیے سائن ان کریں","signInBody":"اس اوزار میں آپ کی اپنی تحقیق ہوتی ہے، اس لیے اکاؤنٹ چاہیے۔",
 "signIn":"سائن ان","required":"یہ خانہ ضروری ہے۔","invalidRange":"کم از کم زیادہ سے زیادہ سے بڑا نہیں ہو سکتا۔",
 "unsaved":"غیر محفوظ تبدیلیاں صرف اس ٹیب میں ہیں۔ ابھی کہیں محفوظ نہیں ہوئیں۔",
 "discard":"تبدیلیاں چھوڑیں","keepEditing":"لکھنا جاری رکھیں","dirtyTitle":"غیر محفوظ تبدیلیوں کے ساتھ جائیں؟",
 "appliedLocally":"انتخاب اس صفحے پر بدل گئے۔ کوئی سروس نہیں بلائی گئی اور کوئی اعداد نہیں بنے۔",
 "addRule":"اصول شامل کریں","removeRule":"اصول ہٹائیں","moveUp":"اوپر لے جائیں","moveDown":"نیچے لے جائیں",
 "graphView":"گراف منظر","listView":"فہرست منظر","tableView":"جدول منظر","mapView":"نقشہ منظر",
 "previousMonth":"پچھلا مہینہ","nextMonth":"اگلا مہینہ","online":"آپ دوبارہ آن لائن ہیں۔","offline":"آپ آف لائن ہیں۔",
 "retryConnection":"رابطہ دوبارہ جانچیں","copyMessage":"پیغام نقل کریں","copied":"نقل ہو گیا۔ اپنے معمول کے مدد ذریعے میں چسپاں کریں۔",
 "watchlistHeading":"آپ کی نگرانی فہرست","watchlistEmpty":"نگرانی فہرست خالی ہے۔ تلاش یا فہرست سے کمپنیاں شامل کریں۔",
 "openCompany":"کمپنی کھولیں","browseCompanies":"کمپنیاں دیکھیں","searchCompanies":"کمپنیاں تلاش کریں",
 "columnsNote":"دکھائے گئے کالم","gainers":"بڑھنے والے","losers":"گرنے والے","standalone":"الگ سہ ماہی","cumulative":"سال تا حال",
 "filters":"انتخاب","results":"نتائج","details":"تفصیل","nextStep":"اب آپ کیا کر سکتے ہیں",
 "nextStepBody":"نیچے جڑے کام کرنے والے اوزار استعمال کریں، یا سروس جڑنے پر واپس آئیں۔",
 "fields":{k:v[1] for k,v in LABELS.items()},
 "families":{"public":"عوامی","home":"آپ کی تحقیق","markets":"بازار","discovery":"تلاش","company":"کمپنی تحقیق","evidence":"ثبوت","exposure":"کمپنیوں پر اثر","comparison":"موازنہ","assistant":"معاون","personal":"ذاتی تحقیق","reports":"رپورٹس","portfolio":"تعلیمی پورٹ فولیو","settings":"ترتیبات","admin":"انتظام","operations":"عملیات","system":"رابطہ","commercial":"تجارتی"},
 "surfaces":{s[1]:{"title":s[6],"purpose":s[8]} for s in S},
}

def main():
    assert len(S)==105, len(S)
    assert len({s[0] for s in S})==105 and len({s[1] for s in S})==105
    lines=["/** FE-03 workspace surface manifest: interface definitions only.",
           " * No data values live here; every surface renders honest states",
           " * until its supporting service is connected. */",
           "export type SurfaceAccess = \"public\" | \"user\" | \"admin\";",
           "export interface WorkspaceSurface { id: string; slug: string; family: string;",
           "  kind: string; access: SurfaceAccess; fields: string[]; columns: string[]; primary: string; }",
           "export const WORKSPACE_SURFACES: WorkspaceSurface[] = ["]
    for s in S:
        lines.append("  { id: %s, slug: %s, family: %s, kind: %s, access: %s, fields: %s, columns: %s, primary: %s }," % (
            json.dumps(s[0]),json.dumps(s[1]),json.dumps(s[2]),json.dumps(s[3]),json.dumps(s[4]),
            json.dumps(s[9]),json.dumps(s[10]),json.dumps(s[11] if len(s)>11 else "open")))
    lines.append("];")
    lines.append("export function surfaceBySlug(slug: string | null): WorkspaceSurface | null {")
    lines.append("  return WORKSPACE_SURFACES.find((s) => s.slug === slug) ?? null;")
    lines.append("}")
    out=ROOT/"frontend/src/features/workspace/surfaces.ts"
    out.write_text("\n".join(lines)+"\n")
    for lang,data in [("en",COMMON_EN),("ur",COMMON_UR)]:
        p=ROOT/f"packages/i18n/src/{lang}.json"
        bundle=json.loads(p.read_text())
        bundle["workspace"]=data
        bundle.setdefault("nav",{})["workspace"]="Research tools" if lang=="en" else "تحقیقی اوزار"
        p.write_text(json.dumps(bundle,ensure_ascii=False,indent=2)+"\n")
    print("surfaces",len(S))
if __name__=="__main__": main()
