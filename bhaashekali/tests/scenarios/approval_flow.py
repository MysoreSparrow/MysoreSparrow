from bhaashekali.adapters.fake import FixtureLessonBuilder
from bhaashekali.adapters.fake.lesson_builder import FIXTURE_TEXT
from bhaashekali.application.lesson_service import LessonService
from bhaashekali.application.profile_service import ProfileService
from bhaashekali.application.session_service import SessionService
from bhaashekali.application.source_service import SourceService
from bhaashekali.bootstrap import build_services
from bhaashekali.config import Settings
from bhaashekali.domain.errors import BhaasheKaliError
from bhaashekali.domain.lessons import LessonStatus
from bhaashekali.domain.profiles import LearnerMode
from bhaashekali.domain.sources import *
from bhaashekali.storage.database import Database
from bhaashekali.storage.migrations import upgrade_to_head
from bhaashekali.ui import render
from bhaashekali.ui.presenters import LibraryPresenter
P=[0,0]
def check(n,c): P[0 if c else 1]+=1; print(("PASS " if c else "FAIL ")+n)
def code(fn):
    try: fn(); return None
    except BhaasheKaliError as e: return e.code.value
db=Database.in_memory(); upgrade_to_head(db.engine); s=Settings(_env_file=None)
Pf=ProfileService(db); Sv=SourceService(db,s.limits)
adult=Pf.create(display_name="A",mode=LearnerMode.INDEPENDENT); other=Pf.create(display_name="B",mode=LearnerMode.GUIDED); child=Pf.create(display_name="C",mode=LearnerMode.PLAY)
def src(pid,prepared=False):
    r=SourceImportRequest(kind=SourceKind.LEARNER_NOTES,title="T",text=FIXTURE_TEXT,access_basis=AccessBasis.LEARNER_NOTES)
    x=(Sv.install_prepared if prepared else Sv.import_source)(pid,r); Sv.confirm(pid,x.id); return x
L=LessonService(db,FixtureLessonBuilder(),s.learning,needs_approval=True); Ses=SessionService(db)
sa=src(adult.id); les=L.build(adult.id,sa.id)
check("generated lesson is stored as a draft",L.summary(adult.id,les.id).status is LessonStatus.DRAFT)
check("draft cannot be started",code(lambda: Ses.start_learn(adult.id,les.id))=="ACTION_NOT_ALLOWED")
check("learner view of a draft carries no answers",'"expected"' not in les.model_dump_json() and '"hints"' not in les.model_dump_json())
rev=L.draft_review(adult.id,les.id)
check("adult sees the answer keys of the draft",any(st.expected for st in rev.steps) and len(rev.steps)==len(les.steps))
check("another profile cannot review it",code(lambda: L.draft_review(other.id,les.id))=="CONTENT_UNAVAILABLE" or code(lambda: L.draft_review(other.id,les.id))=="ACTION_NOT_ALLOWED")
check("another profile cannot approve it",code(lambda: L.approve(other.id,les.id)) is not None)
sc=src(child.id,prepared=True); cles=L.build(child.id,sc.id)
check("child profile cannot review keys",code(lambda: L.draft_review(child.id,cles.id))=="ACTION_NOT_ALLOWED")
check("child profile cannot approve",code(lambda: L.approve(child.id,cles.id))=="ACTION_NOT_ALLOWED")
check("approve makes it ready",L.approve(adult.id,les.id).status is LessonStatus.READY)
check("approved lesson can start",code(lambda: Ses.start_learn(adult.id,les.id)) is None)
check("approving again is refused",code(lambda: L.approve(adult.id,les.id))=="ACTION_NOT_ALLOWED")
check("a ready lesson cannot be reviewed for keys",code(lambda: L.draft_review(adult.id,les.id))=="ACTION_NOT_ALLOWED")
check("a ready lesson cannot be discarded",code(lambda: L.discard_draft(adult.id,les.id))=="ACTION_NOT_ALLOWED")
les2=L.build(adult.id,sa.id); L.discard_draft(adult.id,les2.id)
check("discard removes the draft",all(x.id!=les2.id for x in L.list(adult.id)))
# presenter + html with the real app wiring (fake provider => no approval; ollama-like => approval)
svc=build_services(s,db); lib=LibraryPresenter(svc)
b=lib.build(adult.id,sa.id); check("fake provider builds ready lessons (no approval needed)","draft" not in (b.value or "").lower())
svc2=svc.__class__(**{**svc.__dict__,"lessons":L}); lib2=LibraryPresenter(svc2)
b2=lib2.build(adult.id,sa.id); check("presenter says it was built as a draft",b2.value is not None and "draft" in b2.value.lower())
d=lib2.drafts(adult.id); check("drafts listed for the adult",len(d.value or ())==1)
check("no drafts listed for the child",(lib2.drafts(child.id).value or ())==())
r=lib2.review(adult.id,d.value[0].lesson_id); html=render.draft_review_html(r.value)
check("review page shows the key and the warning","Answer:" in html and "spoils" in html)
rv=r.value; evil=rv.model_copy(update={"objective":"<script>alert(1)</script>","steps":(rv.steps[0].model_copy(update={"prompt":"<img src=x onerror=1>","expected":"<b>x</b>"}),)})
h2=render.draft_review_html(evil)
check("review html escapes lesson text","<script>" not in h2 and "<img" not in h2 and "<b>x</b>" not in h2)
check("approve through the presenter",lib2.approve(adult.id,d.value[0].lesson_id).value is not None and (lib2.drafts(adult.id).value or ())==())
check("child review through presenter is an error",lib2.review(child.id,cles.id).error is not None)
print(f"\n{P[0]} passed, {P[1]} failed")
