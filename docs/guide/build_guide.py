"""Build output/pdf/EngageIQ_Technical_Guide_and_Walkthrough.pdf (needs reportlab and pillow; Windows fonts)."""
from pathlib import Path
from xml.sax.saxutils import escape
import json
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, Table, TableStyle
from PIL import Image

root = Path(__file__).resolve().parents[2]
here = Path(__file__).resolve().parent/'assets'
out = root/'output/pdf/EngageIQ_Technical_Guide_and_Walkthrough.pdf'
result = json.loads((out.parent/'EngageIQ_Caption_Benchmark.json').read_text())
width,height = A4
margin=46
body_width=width-2*margin
ink=HexColor('#172E27')
teal=HexColor('#146552')
muted=HexColor('#445951')
line=HexColor('#D6E3DB')
surface=HexColor('#F1F6F3')
navy=HexColor('#112E26')
for n,f in [('UI','segoeui.ttf'),('UI-B','segoeuib.ttf'),('Mono','consola.ttf')]:
    pdfmetrics.registerFont(TTFont(n,str(Path('C:/Windows/Fonts')/f)))
pdfmetrics.registerFontFamily('UI',normal='UI',bold='UI-B',italic='UI',boldItalic='UI-B')
c=canvas.Canvas(str(out),pagesize=A4)
c.setTitle('EngageIQ Technical Guide and Walkthrough')
c.setAuthor('EngageIQ project')
c.setSubject('Caption benchmark, codebase architecture and illustrated site walkthrough')
page_no=0
y=0

def p(text, size=11, leading=None, color=ink, space=10, font='UI', x=margin, w=body_width):
    global y
    style=ParagraphStyle('body',fontName=font,fontSize=size,leading=leading or size*1.43,textColor=color)
    node=Paragraph(text,style)
    _,h=node.wrap(w,750)
    y-=h
    if y<51:
        raise ValueError(f'Page {page_no} overflow near {text[:65]}')
    node.drawOn(c,x,y)
    y-=space

def link(text,url):
    p(f'<link href="{escape(url)}" color="#146552">{escape(text)}</link>',10,space=6)

def sub(text):
    p(escape(text),14,font='UI-B',color=teal,space=6)

def label(text):
    p(escape(text.upper()),8.6,font='UI-B',color=teal,space=6)

def start(section,title,subtitle=None,key=None):
    global y,page_no
    if page_no:
        c.showPage()
    page_no+=1
    y=height-62
    c.setStrokeColor(line)
    c.line(margin,43,width-margin,43)
    c.setFillColor(muted)
    c.setFont('UI',8)
    c.drawString(margin,28,'ENGAGEIQ  /  TECHNICAL GUIDE')
    c.drawRightString(width-margin,28,f'{page_no:02d}')
    key=key or f'page{page_no}'
    c.bookmarkPage(key)
    c.addOutlineEntry(title,key)
    label(section)
    p(escape(title),28,31,font='UI-B',space=9)
    if subtitle:
        p(escape(subtitle),10.8,15,color=muted,space=17)
    else:
        y-=12

def card(text):
    global y
    st=ParagraphStyle('card',fontName='UI',fontSize=10.6,leading=15,textColor=ink)
    node=Paragraph(text,st)
    _,h=node.wrap(body_width-24,700)
    if y-h-22<52:
        raise ValueError(f'Card overflow on page {page_no}')
    c.setFillColor(surface)
    c.roundRect(margin,y-h-18,body_width,h+18,7,fill=1,stroke=0)
    node.drawOn(c,margin+12,y-h-9)
    y-=h+29

def bullets(texts):
    for idx,text in enumerate(texts,1):
        p(f'<b>{idx:02d}</b>&nbsp;&nbsp;&nbsp;{text}',10.4,14,space=7)

def table(headers,rows,sizes):
    global y
    st=ParagraphStyle('cell',fontName='UI',fontSize=9.2,leading=12,textColor=ink)
    head=ParagraphStyle('thead',parent=st,fontName='UI-B',textColor=white)
    cells=[[Paragraph(escape(str(v)),head) for v in headers]]
    cells += [[Paragraph(escape(str(v)),st) for v in row] for row in rows]
    t=Table(cells,colWidths=[body_width*s for s in sizes])
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),navy),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[surface,white]),
        ('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),6),
        ('TOPPADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,0),(-1,-1),.35,line)]))
    _,h=t.wrap(body_width,780)
    y-=h
    if y<51:
        raise ValueError(f'Table overflow on page {page_no}')
    t.drawOn(c,margin,y)
    y-=14

def join(parts,stack):
    if len(parts)==1:
        return parts[0]
    gap=24
    if stack:
        size=(max(i.width for i in parts),sum(i.height for i in parts)+gap*(len(parts)-1))
    else:
        size=(sum(i.width for i in parts)+gap*(len(parts)-1),max(i.height for i in parts))
    sheet=Image.new('RGB',size,'white')
    at=0
    for part in parts:
        sheet.paste(part,(0,at) if stack else (at,0))
        at+=(part.height if stack else part.width)+gap
    return sheet

def img(name,max_height,clip=None,caption=None,stack=False):
    global y
    with Image.open(here/(name+'.png')) as original:
        im=original.convert('RGB')
    if clip:
        im=join([im.crop((round(im.width*a),round(im.height*b),round(im.width*d),round(im.height*e)))
                 for a,b,d,e in ([clip] if isinstance(clip,tuple) else clip)],stack)
    scale=min(body_width/im.width,max_height/im.height)
    w,h=im.width*scale,im.height*scale
    x=margin+(body_width-w)/2
    if y-h<52:
        raise ValueError(f'Image overflow on page {page_no}: {name}')
    c.drawImage(ImageReader(im),x,y-h,w,h)
    c.setStrokeColor(line)
    c.setLineWidth(.45)
    c.rect(x,y-h,w,h,stroke=1,fill=0)
    y-=h+6
    if caption:
        p(caption,8.7,12,color=muted,space=10)

def code(lines):
    global y
    h=13*len(lines)+15
    c.setFillColor(surface)
    c.roundRect(margin,y-h,body_width,h,6,fill=1,stroke=0)
    c.setFillColor(ink)
    c.setFont('Mono',9)
    for i,l in enumerate(lines):
        assert pdfmetrics.stringWidth(l,'Mono',9) < body_width-22, l
        c.drawString(margin+11,y-14-i*13,l)
    y-=h+12

def score_rows(key):
    return [(name, f"{d['posts']} / {d['pages']}",*[f"{d['mae'][m]:,.2f}" for m in ('median','metadata_ridge','caption_ridge')])
            for name,d in zip(('Later, seen pages','Later, held-out pages'),result[key]['cohorts'].values())]

def compare_chart():
    global y
    y-=8
    base=y
    startx=margin+145
    w=body_width-209
    c.setFont('UI-B',9)
    c.setFillColor(teal)
    c.drawString(margin,base,'Caption Ridge MAE relative to each baseline')
    c.setFont('UI',8)
    c.setFillColor(muted)
    c.drawString(startx,base-15,'Lower is better · 1.0× is the baseline')
    for i,(name,key,k) in enumerate([
        ('TopPosts · seen','topposts','later_seen_pages'),('TopPosts · held out','topposts','later_held_out_pages'),
        ('Bright Data · seen','brightdata','later_seen_pages'),('Bright Data · held out','brightdata','later_held_out_pages')
    ]):
        yy=base-38-i*40
        vals=result[key]['cohorts'][k]['mae']
        c.setFont('UI',9)
        c.setFillColor(ink)
        c.drawString(margin,yy-6,name)
        for j,baseline in enumerate(('metadata_ridge','median')):
            ratio=vals['caption_ridge']/vals[baseline]
            c.setFillColor(teal if j==0 else HexColor('#B27734'))
            c.rect(startx,yy-j*13,w*ratio/1.6,8,stroke=0,fill=1)
            c.setFont('UI',8.5)
            end=w*ratio/1.6
            c.drawString(startx+(max(end,w/1.6) if ratio<1 else end)+6,yy-j*13,f'{ratio:.2f}x')
    c.setStrokeColor(HexColor('#80938A'))
    c.setDash(2,2)
    c.line(startx+w/1.6,base-169,startx+w/1.6,base-26)
    c.setDash()
    y=base-192
    p('<font color="#146552"><b>Green</b></font> vs metadata-only Ridge &nbsp;&nbsp;&nbsp; <font color="#B27734"><b>Ochre</b></font> vs training median',9,color=muted)

def walk(title,subtitle,name,crop,cap,steps,extra=None,maxh=336,zoomh=127,stack=False):
    keys={'Overview':'overview','Draft planner inputs':'draft','Engagement predictor':'predict','Datasets and uploads':'upload'}
    start('Site walkthrough',title,subtitle,keys.get(title))
    img(name,min(maxh,471-zoomh),caption='Screen capture from the running local app with demonstration data.')
    label('Close-up')
    zoom=name if extra is None else extra
    img(zoom,zoomh,clip=crop,caption=cap,stack=stack)
    bullets(steps)

start('Implementation guide and benchmark','EngageIQ','How the application runs, how to use every screen, and how caption features performed on real posts.','cover')
card('<b>Phase 4 result.</b> Caption TF-IDF improved on metadata-only Ridge in all four test cohorts. The training median had the lowest mean absolute error in all four. The live app still uses its bundled historical model.')
p('EngageIQ is a localhost Facebook research application. It explores historical reactions, comments and shares, estimates interaction counts for posting scenarios, and saves draft plans with their supporting evidence.',13,19,space=18)
img('system',255,caption='Overview of the browser, Flask services, data files and optional editorial service.')
sub('Read the guide in three parts')
bullets(['<b>Benchmark</b> — source quality, time and page holdouts, results, and reproduction.',
         '<b>Codebase</b> — startup, browser requests, data preparation, models, storage, API and verification.',
         '<b>Walkthrough</b> — live screenshots and enlarged details from all nine navigation views.'])

start('Contents','Guide map',key='contents')
for a,b,key in [
 ('Benchmark conclusion','3','result'),('Datasets and holdout design','4–5','sources'),
 ('Interpretation and reproduction','6','reproduce'),
 ('Startup and project map','7–8','startup'),('Data preparation and prediction','9–10','data'),
 ('Planner, storage and tests','11–13','plannerflow'),
 ('Overview and analytics screens','14–17','overview'),
 ('Draft planner and saved plans','18–20','draft'),
 ('Prediction, evaluation and history','21–23','predict'),
 ('Uploads and filtered export','24–25','upload'),('References','26','refs')]:
    yy=y
    p(f'<b>{a}</b>  <font color="#445951">· {b}</font>',13,space=12)
    c.linkRect('',key,(margin,y+4,width-margin,yy),relative=0,thickness=0)
card('Use the bookmarks in your PDF viewer or select a contents entry to jump to a section. The benchmark results JSON keeps the full-precision scores, cohorts, retained row counts and source hashes.')

start('01 / Phase 4 benchmark','Caption features helped Ridge','The training median had the lowest MAE in every headline cohort. Lower MAE is better.','result')
sub('TopPosts · 2022')
table(['Test cohort','Posts / pages','Median','Metadata Ridge','Caption Ridge'],score_rows('topposts'),[.30,.16,.15,.19,.20])
sub('Bright Data public sample · 2023–2024 subset')
table(['Test cohort','Posts / pages','Median','Metadata Ridge','Caption Ridge'],score_rows('brightdata'),[.30,.16,.15,.19,.20])
compare_chart()
p('TopPosts measures likes plus comments. Bright Data measures its reported likes plus comments and shares. Compare models within a row, where the target and evaluated posts are identical.')
card('<b>Deployment conclusion.</b> This experiment gives evidence of incremental text signal inside Ridge. It gives no performance case for replacing a simple median forecast or promoting this experimental model into the app.')

start('01 / Phase 4 benchmark','Where the observations came from','Both sources contain real post text, engagement counters and identifiers for multiple publishers.','sources')
table(['Source','Raw and retained','Outcome'],[
 ('TopPosts Facebook Initial Dataset', '1,289 worksheet rows → 1,243 posts / 37 page labels. 27 Feb–27 Mar 2022.', 'Recorded Likes + recorded Comments.'),
 ('Bright Data Facebook Posts by Profile sample','1,000 rows → 941 posts / 25 profile IDs after 1 Jan 2023. Through 16 Jul 2024.','Reported likes + num_comments + num_shares.')],[.30,.43,.27])
sub('TopPosts is the broader page test')
p('Use the <b>Top 10 Posts</b> worksheet, original-language Message(Initial), Page and Date fields. The display text in the Link column repeats, so read the underlying hyperlink target as the post key. Sum the two integer outcome fields. Use the recorded calendar day for the cutoff and omit time of day because its timezone is unspecified.')
p('The worksheet contains 37 distinct Page labels. Use that observed count for this experiment. Drop 37 rows with missing captions and nine duplicated post IDs or normalized captions. Published workbook metadata gives one data-processing date and post ages of 302–330 days, so the observed counts span different ages. The worksheet title indicates selected top posts.')
sub('Bright Data adds later observations')
p('Use content, post_id, profile_id, date_posted and the source’s Post/Reel category. Parse the quoted UTC timestamp and require all three engagement counters. Remove 22 incomplete rows, 34 complete rows from before 2023 and three duplicates. The retained sample is dominated by one profile. Its capture window is unspecified.')
card('No page-like or paid value was fabricated. TopPosts supplies neither field and has no format column. The Bright Data sample does not establish page likes at posting time and marks all rows as unsponsored. The Ridge variants therefore use the same available, varying metadata within each source.')
link('TopPosts · Zenodo DOI 10.5281/zenodo.8073727','https://doi.org/10.5281/zenodo.8073727')
link('Bright Data · Public Facebook sample and schema','https://github.com/luminati-io/Facebook-dataset-samples')

start('01 / Phase 4 benchmark','Holdouts and model design','The comparison fits each model on earlier posts, then scores its forecasts on later posts.')
img('study',233,caption='The same fitted models are evaluated on two disjoint test cohorts.')
table(['Source','Training set','Test construction'],[
 ('TopPosts','614 earlier posts from 27 pages.','Cutoff 19 Mar 2022. Select held-out page labels by a deterministic SHA-256 bucket. Exclude all 250 earlier posts from held-out pages.'),
 ('Bright Data','588 earlier posts from 16 profiles.','Cutoff 1 Jan 2024. Hold out all profiles with no eligible post before the cutoff.')
 ],[.21,.29,.50])
sub('Three candidates')
bullets(['<b>Median.</b> Predict the median of observed training outcomes for every post.',
         '<b>Metadata Ridge.</b> One-hot-encode varying calendar metadata and any available format or promotion fields. Optional page likes use log1p and scaling. Fit Ridge with alpha = 10.',
         '<b>Caption Ridge.</b> Add character TF-IDF n-grams of length 1–4, with sublinear term frequency and up to 12,000 features. Keep the same Ridge settings.'])
p('Preprocessing and vocabulary fit on training rows only. Clip negative predictions at zero before scoring. Mean absolute error is the average absolute gap between predicted and observed counts. Test page identifiers define the split and are excluded from predictors.',10.6)

start('01 / Phase 4 benchmark','What the test establishes','The apparent caption gain depends on which baseline you compare it with.','reproduce')
table(['Cohort','Caption vs metadata Ridge','Caption vs median'],[
 (f'{series} · {cohort}',f'{(1-d["mae"]["caption_ridge"]/d["mae"]["metadata_ridge"])*100:.1f}% lower',
  f'{(d["mae"]["caption_ridge"]/d["mae"]["median"]-1)*100:.1f}% higher')
 for key,series in [('topposts','TopPosts'),('brightdata','Bright Data')]
 for cohort,d in zip(('seen','held out'),result[key]['cohorts'].values())],[.34,.33,.33])
p('Equal-weighting pages also leaves the TopPosts median in first place. On held-out pages, page-macro MAE is 277.89 for the median, 357.08 for metadata Ridge and 345.50 for caption Ridge. The 2024 held-out sample has only nine posts, each from a different profile. Its seen-page test represents one profile.')
p('TopPosts is a selected collection of cultural institutions. Bright Data has coarse format labels and uneven profile coverage. Engagement was observed at varying or unverified ages. These results measure retrospective count prediction for the sampled posts. They provide limited evidence about current brand pages and the effect of editing a draft.')
sub('Reproduce from the repository root')
p('Download the source workbook and CSV from the linked releases on page 26. The workbook reader requires openpyxl in the evaluation environment. The running web app uses only its existing dependencies.',10.4)
code([r'.\.venv\Scripts\python -m pip install openpyxl==3.1.5',
      r'.\.venv\Scripts\python -m scripts.run_caption_benchmark `',
      r'  --topposts .\topposts.xlsx --brightdata .\brightdata.csv `',
      r'  --output .\output\pdf\EngageIQ_Caption_Benchmark.json'])
p('The command writes aggregate JSON. The original sources and the two derived feature sets stay separate. For another normalized input, use <b>python -m ml.evaluate_captions --help</b>.',10.5)

start('02 / Codebase','Start and verify the server','The Windows launcher prepares the environment and opens the local app after it responds.','startup')
img('startup',183,caption='Startup path used by START_ENGAGEIQ.cmd.')
bullets(['<b>Environment.</b> The launcher locates 64-bit Python 3.13, creates <b>.venv</b> when needed, installs the versions in requirements-lock.txt and runs pip check.',
 '<b>Preflight.</b> scripts/preflight.py checks raw and processed files, repairs missing assets, loads the trusted Joblib models, runs prediction, and checks the analytics API. It can recover the bundled Chart.js file.',
 '<b>Server.</b> scripts/run_server.py imports create_app, probes the workspace health endpoint, then reuses a matching instance or binds an available loopback port from 5055 to 5065.',
 '<b>Browser.</b> The script opens the URL after the health check succeeds. Ctrl+C in that server terminal stops the local process.'])
sub('Useful entry points')
code([r'.\START_ENGAGEIQ.cmd',r'.\START_ENGAGEIQ.cmd -SetupOnly',
      r'.\.venv\Scripts\python scripts\run_server.py --no-browser',
      r'.\.venv\Scripts\python -m pytest -q tests'])
p('The direct app.py entry also calls create_app and listens on 127.0.0.1:5055. Use the launcher for repair and port selection.')

start('02 / Codebase','Repository map','Start with the entry point for the behavior you want to trace.')
table(['Location','Responsibility'],[
 ('app.py, START_ENGAGEIQ.cmd, run.ps1','Direct Flask entry and Windows launcher.'),
 ('scripts/run_server.py, scripts/preflight.py','Local binding, readiness, dependency and artifact recovery.'),
 ('scripts/download_datasets.py, scripts/prepare_datasets.py','Download UCI sources, record file digests and prepare CSVs.'),
 ('backend/__init__.py','App factory, session owner, route registration, inference and response handling.'),
 ('backend/data.py, backend/analytics.py','Cleaning, column aliases, feature derivation and grouped historical aggregations.'),
 ('backend/planner.py','Common historical cohorts, local/editorial review, receipts and plan endpoints.'),
 ('templates/index.html, static/js/app.js','HTML shell, hash navigation, controls, fetch, tables and Chart.js rendering.'),
 ('static/js/planner.js, static/css/style.css, static/vendor/','Planner forms and saved views, shared responsive styling and local Chart.js distribution.'),
 ('ml/train.py, scripts/train_models.py','Train bundled predictor and K-Means, then write models and evaluation metrics.'),
 ('ml/evaluate_captions.py, scripts/run_caption_benchmark.py','Offline caption ablation and reproduction adapters for the benchmark sources.'),
 ('data/raw/, data/processed/, models/','Source CSVs, prepared datasets, quality report and Joblib/JSON artifacts.'),
 ('instance/, tests/, docs/','Runtime-only user state, repeatable checks and project reference material.'),
 ('docs/guide/','Generator, diagram sources and screen captures for this PDF.'),
 ('scripts/package_project.py','Builds a portable ZIP with project files. Runtime state and the virtual environment are excluded.')
 ],[.44,.56])
p('Browser pages use URL hashes such as <b>#overview</b> and <b>#planner</b>. The Flask template supplies the shell. JavaScript updates the selected view and fetches JSON from the matching endpoint.',10.4)

start('02 / Codebase','Two datasets power the live app','The historical archive and prediction training file have different sources and roles.','data')
img('data',262,caption='Historical analytics and predictor training run through separate datasets.')
sub('Historical path')
p('Download and prepare Facebook Live Sellers in Thailand from UCI. Drop empty columns and rejected rows, normalize post type and parse publication timestamps. Keep finite, nonnegative counters and remove duplicate posts. Compute <b>reactions + comments + shares</b> and derive month, weekday and hour. Reactions already include likes.')
p('The dashboard summarizes the selected subset using Pandas groupby operations. Totals, mean and median, format statistics, monthly totals, reaction totals, heatmap cells and standout posts all come from that subset.')
sub('Segmentation')
p('Offline training applies log1p and scaling to the three outcome counts. K-Means tests k = 2 to 5 and scores a fixed sample of up to 2,000 rows by silhouette. The winning k = 2 yields 5,465 and 1,585 labeled posts. The API groups these existing labels. Uploaded CSV rows have descriptive analytics without learned cluster labels.')

start('02 / Codebase','Train and serve predictions','The live estimator demonstrates forecasting with seven values known before publication.')
table(['Stage','Implementation'],[
 ('Input and target','Facebook Metrics, 500 posts from one brand in 2014. Use page likes, format, category, month, weekday, hour and promotion to predict provided total interactions.'),
 ('Chronological split','345 posts from months 1–9 for development and 155 posts from months 10–12 for holdout. Expanding folds validate on months 6–9.'),
 ('Training transforms','Fit imputation, standardization and one-hot encoding within each training fold. Ignore categories unseen during fitting.'),
 ('Model selection','Compare the median and four regressors with raw and logarithmic targets. Choose the lowest mean fold MAE. Log-target Ridge is the bundled winner.'),
 ('Serving','Flask validates input bounds, lazily loads the trusted estimator, clips negative values to zero, and reports a training-relative level and out-of-range likes warning when applicable.')
 ],[.25,.75])
sub('Artifacts')
p('<b>engagement_model.joblib</b> carries the selected pipeline. <b>clustering_model.joblib</b> carries the historical cluster model and scaler. <b>model_metrics.json</b> stores the model comparison, holdout metrics, model metadata, page-likes range, thresholds and actual/predicted pairs.')
card('The live Ridge has historical holdout MAE 135.86, RMSE 252.03 and R² -0.011. The median baseline has MAE 136.71. The separate Phase 4 benchmark writes aggregate evidence and does not publish an estimator into the serving path.')
sub('Validation at the API boundary')
p('Accepted formats are Photo, Video, Status and Link. Category uses 1–3, month 1–12, weekday 1–7 with Sunday first, hour 0–23 and Paid 0 or 1. Page likes must be an integer from 1 to 1,000,000,000.')

start('02 / Codebase','How the planner works','One draft, two independent input sets, a shared historical source and a saved snapshot.','plannerflow')
img('planner',255,caption='Comparison and save use separate requests. The draft and evidence are captured together.')
sub('Compare the same kind of evidence')
p('backend/planner.py applies the shared source and inclusive date range. It looks for format plus weekday plus six-hour window, then format plus weekday, then format alone. Both scenarios use the same tier. Each cohort needs at least 20 posts to display median and quartiles. Promotion and page likes are predictor inputs, outside the archive’s historical match criteria.')
sub('Editorial review and save')
p('Local editorial checks look for cues such as a short draft, a dense line, or a missing next step. When OpenAI is configured and enabled for the comparison, the backend sends the draft and cohort aggregates. The model selects editorial actions from a fixed catalog and may return exact draft excerpts. The server validates the action IDs and verifies excerpts against the draft before display.')
p('Compare returns a time-limited signed receipt tied to the session owner. Save checks that receipt and records the submitted title plus the trusted snapshot. The same receipt yields the same saved ID. Opening a plan restores the stored evidence from that run.')

start('02 / Codebase','State, API and browser behavior','The app uses a single browser owner ID for uploads, predictions and saved plans.')
img('storage',170,caption='The database stores history and plan snapshots. The uploaded dataset lives as a CSV.')
table(['HTTP route','Role'],[
 ('GET / · GET /api/health','Serve the application shell or identify the local workspace.'),
 ('GET /api/analytics · GET /api/export','Apply dataset, format and date filters. Return JSON aggregates or matching rows as CSV.'),
 ('POST /api/upload','Parse a CSV, validate rows and save the current browser’s accepted dataset.'),
 ('GET /api/model','Return the bundled model metrics, evaluation points and provenance.'),
 ('POST /api/predict · GET /api/history','Validate fields and estimate interactions. Save a prediction and list the latest 100 for this browser.'),
 ('POST /api/plans/compare','Calculate A/B evidence and estimates, generate review and return a signed receipt.'),
 ('POST /api/plans · GET /api/plans','Save a named receipt and list this browser’s recent plans.'),
 ('GET /api/plans/<uuid>','Open the owner-matched saved snapshot.')
 ],[.47,.53])
p('The signed cookie identifies an owner. <b>instance/engageiq.sqlite</b> holds predictions and plans, while one owner-specific CSV holds the active upload. Plan fields include the UUID, owner, title, creation time and JSON snapshot. HTML rendering escapes user draft and title text.',10.4)

start('02 / Codebase','Operate, verify and troubleshoot','The guided session uses a fresh browser and separate local storage.')
table(['If you want to…','Use this path'],[
 ('Repair missing generated assets','Run START_ENGAGEIQ.cmd. Preflight repairs source/model dependencies before launching.'),
 ('Check the running app','Use the URL shown in the launcher. /api/health identifies the workspace.'),
 ('Enable editorial AI','Set OPENAI_API_KEY and ENGAGEIQ_AI_MODEL before starting the server. Select the draft planner checkbox for the current request.'),
 ('Review drafts offline','Use the default local review. It also handles a failed optional AI request.'),
 ('Retain previous plans','Use the same browser profile and back up the database and instance key as a pair.'),
 ('Understand an empty cohort','Check the dataset, date range and post format. Fewer than 20 matches suppress historical median and spread.'),
 ('Understand upload failures','Use a UTF-8 CSV, at most 8 MB and 100,000 rows, with the required columns. Check the UI’s rejection or validation message.'),
 ('Rerun project tests','Run python -m pytest -q tests through the project’s virtual environment.')
 ],[.37,.63])
sub('What was checked for this guide')
p('All 16 project tests passed. A fresh-browser run exercised all nine navigation views, two predictions, scenario comparison, plan save and reopen, upload validation, filtering and CSV download. The downloaded file contained the same single video row shown in the filtered view.')
p('The optional AI integration is covered by a mocked response and a fallback test. The screenshots show the local review mode. Capturing and saving the demonstration used an isolated temporary SQLite file and upload folder.')
card('The rest of the PDF uses full-view captures for orientation and enlarged crops for controls and output. The public benchmark data is evaluated offline. Site walkthrough values come from the live app’s bundled UCI inputs or the labeled four-row demo upload.')

walk('Overview','Entry view · #overview','out01_overview',(.235,.245,.975,.52),
     'Zoom · dataset controls and headline cards.',
     ['Select a dataset, a format and optional dates. The page reloads the matching historical metrics.',
      'Read post count and total interactions with average and median. The unfiltered demo has 7,050 posts and 3,486,195 interactions.',
      'Scroll for reaction breakdown and standout posts. Export data downloads rows matching the current filters.'],maxh=315,zoomh=142)
walk('Content performance','Analytics view · #content','out02_content',(.25,.74,.98,.93),
     'Zoom · format table with posts, average, median, average comments and shares.',
     ['Compare formats using the two charts, then read the underlying table.',
      'The demo shows 2,334 video posts and 4,288 photo posts. Compare the medians and sample counts alongside the averages.',
      'Change the common date or format filters to recalculate the charts and table.'],maxh=337,zoomh=137)
walk('Posting times','Analytics view · #timing','out03_timing',(.25,.485,.975,.757),
     'Zoom · historical weekday-by-hour heatmap.',
     ['Use filters to choose the comparison set. Darker cells represent larger historical average interaction counts.',
      'Hover or focus a cell to see the reported hour, average and count of matching posts.',
      'Use cell counts to judge how much evidence supports an apparent pattern. Historical source timezone is unspecified.'],maxh=318,zoomh=138)
walk('Engagement segments','Analytics view · #segments','out04_segments',(.625,.55,.95,.715),
     'Zoom · profile table reporting sizes, average interactions, comments and shares.',
     ['Inspect the doughnut for relative cluster sizes and the adjacent table for group behavior.',
      'Group labels come from offline K-Means trained on historical outcomes. Built-in data has two groups.',
      'Uploaded records support descriptive analysis. The segmentation page tells you when learned groups are unavailable.'],maxh=300,zoomh=166)

walk('Draft planner inputs','Planner view · #planner','planner_input',(.235,.36,.975,.655),
     'Zoom · the A/B scenario fields.',
     ['Paste one draft at the top. Enter format and timing for both versions, along with page likes, content category and promotion status.',
      'Set the historical source and optional date range. Both sides use these same filters.',
      'Select Compare scenarios. When configured, the AI checkbox enables a separate editorial request for this draft.'],maxh=356,zoomh=200)
walk('Draft comparison and feedback','Planner results · one matched tier for A and B','planner_result',(0,.04,1,.365),
     'Zoom · matched counts, historical median and experimental estimate.',
     ['Read the matched tier and post count before comparing historical medians.',
      'Use the middle half of observations to see spread. The experimental estimate comes from a second dataset.',
      'Review the local editorial notes or the optional AI suggestions. Draft wording is used for editorial review.'],maxh=345,zoomh=158)
walk('Save and reopen a plan','Planner history · the original comparison remains available','planner_reopened',(0,0,1,1),
     'Zoom · saved plan entry after a successful save.',
     ['Under the current comparison, enter a name and select Save plan.',
      'Select the new entry in Saved plans. The original draft, settings, evidence, estimates and feedback reappear.',
      'Reload and reopen the same plan in the same browser. The stored snapshot is independent of later dashboard filters.'],extra='planner_saved',maxh=358,zoomh=85)

walk('Engagement predictor','Prediction view · #predict','out05_prediction',[(.70,.32,.967,.555),(.70,.555,.967,.79)],
     'Zoom · the second result and the comparison with the pinned first scenario.',
     ['Set the seven pre-publication inputs. Select Predict engagement to view the estimate and training-relative level.',
      'Select Save result as scenario A. Change one field and run another prediction.',
      'Use the test MAE as context for the expected size of prediction error. A scenario difference is an estimate from the historical model.'],extra='out06_scenario',maxh=320,zoomh=156)
walk('Model performance','Evaluation view · #model','out07_model',(.235,.22,.975,.455),
     'Zoom · selected model, train/test split and held-out metrics.',
     ['Read the Ridge result and the median baseline MAE before inspecting the scatterplot.',
      'The validation table compares candidates on expanding month folds. The metric cards describe the later held-out months.',
      'Scroll down for the training provenance and limitations. This screen shows the bundled 2014 prediction experiment.'],maxh=340,zoomh=138)
walk('Prediction history','History view · #history','out08_history',(.25,.28,.98,.59),
     'Zoom · two demo predictions from the same browser.',
     ['Run a prediction and open Prediction history. The list shows the submitted inputs and estimated count.',
      'The demo’s organic scenario returned 112.1 interactions and the promoted scenario returned 113.9.',
      'Predictions appear here immediately. Named draft plans are opened from Saved plans on Draft planner.'],maxh=316,zoomh=138)
walk('Datasets and uploads','Data view · #datasets','out09_upload',[(.41,.585,.80,.755),(.255,.795,.655,.88)],
     'Zoom · file selection, validation action and accepted/removed feedback.',
     ['Choose a CSV with post_type, post_date, comments, shares and reactions or likes. An optional post_id helps remove duplicates.',
      'Select Validate & analyze. The demo contains four input rows. One duplicate and one invalid row are removed, leaving two usable posts.',
      'Select Explore uploaded data to open the historical dashboard for the accepted rows.'],maxh=341,zoomh=195,stack=True)
walk('Filter and export uploaded posts','Export is available from the analytical views.','out10_filtered',(.235,.245,.975,.52),
     'Zoom · uploaded dataset, video filter and the matching result.',
     ['In the dataset control, select My uploaded dataset and choose video. The demo now shows one post and 30 interactions.',
      'Select Export data. The browser downloads the selected rows as CSV.',
      'The verified demo export has one video row with 20 reactions, four comments and six shares.'],maxh=325,zoomh=145)

start('References','Sources and reproducibility',key='refs')
sub('Real-data benchmark')
link('Lykouri & Drivas · TopPosts Facebook Initial Dataset · CC BY 4.0','https://doi.org/10.5281/zenodo.8073727')
link('TopPosts source workbook download','https://zenodo.org/api/records/8073727/files/TopPosts_Facebook_Initial_Dataset.xlsx/content')
link('Bright Data · Facebook Posts by Profile · public sample on GitHub','https://github.com/luminati-io/Facebook-dataset-samples')
link('Pinned Bright Data source CSV · commit 189c513','https://raw.githubusercontent.com/luminati-io/Facebook-dataset-samples/189c513d075f854219aad0d03198fea1d42bbbc7/facebook-posts-by-profile.csv')
p('The raw source files are cited at their original locations. The companion JSON contains aggregate metrics and SHA-256 source digests for reproducing this run.')
sub('Bundled application datasets')
link('UCI · Facebook Live Sellers in Thailand · CC BY 4.0','https://doi.org/10.24432/C5R60S')
link('UCI · Facebook Metrics · CC BY 4.0','https://doi.org/10.24432/C5QK55')
sub('Implementation references')
link('Flask documentation','https://flask.palletsprojects.com/')
link('scikit-learn documentation','https://scikit-learn.org/stable/')
link('Chart.js documentation','https://www.chartjs.org/docs/')
link('OpenAI API · Structured Outputs','https://developers.openai.com/api/docs/guides/structured-outputs')
p('Repository evidence includes backend, static, templates, scripts, ml, tests, data and model artifacts. Screenshots are actual browser captures from the local project. They use the original historical source and a separate demonstration browser session.')

assert page_no == 26, page_no
c.save()
print(out)
