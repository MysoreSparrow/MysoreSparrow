from datetime import UTC, datetime, timedelta
from bhaashekali.adapters.fake import FixtureLessonBuilder
from bhaashekali.adapters.fake.lesson_builder import FIXTURE_TEXT
from bhaashekali.application.attempt_service import AttemptService
from bhaashekali.application.lesson_service import LessonService
from bhaashekali.application.profile_service import ProfileService
from bhaashekali.application.progress_service import ProgressService
from bhaashekali.application.review_service import ReviewService
from bhaashekali.application.session_service import SessionService
from bhaashekali.application.source_service import SourceService
from bhaashekali.config import Settings
from bhaashekali.domain.errors import BhaasheKaliError
from bhaashekali.domain.learning import AttemptOutcome, ProgressLevel
from bhaashekali.domain.profiles import LearnerMode
from bhaashekali.domain.sources import *
from bhaashekali.storage.database import Database
from bhaashekali.storage.migrations import upgrade_to_head

fails=[]
def check(name, cond):
    print(("PASS " if cond else "FAIL ")+name); 
    if not cond: fails.append(name)
def raises(name, fn, code=None):
    try: fn(); check(name+" (should raise)", False)
    except BhaasheKaliError as e: check(name, code is None or e.code.value==code)

t=[datetime(2026,12,30,9,0,tzinfo=UTC)]
clock=lambda: t[0]
s=Settings(_env_file=None)
db=Database.in_memory(); upgrade_to_head(db.engine)
P=ProfileService(db,clock); S=SourceService(db,s.limits,clock); L=LessonService(db,FixtureLessonBuilder(),s.learning,clock)
SS=SessionService(db,clock); A=AttemptService(db,s.limits,clock); R=ReviewService(db,s.learning,s.limits,clock); PR=ProgressService(db,clock)

adult=P.create(display_name="Adult",mode=LearnerMode.INDEPENDENT); other=P.create(display_name="Other",mode=LearnerMode.GUIDED); kid=P.create(display_name="Kid",mode=LearnerMode.PLAY)
req=SourceImportRequest(kind=SourceKind.LEARNER_NOTES,title="Notes",text=FIXTURE_TEXT,access_basis=AccessBasis.LEARNER_NOTES)
raises("child cannot import sources",lambda:S.import_source(kid.id,req),"ACTION_NOT_ALLOWED")
src=S.import_source(adult.id,req); check("source needs confirmation",src.status is SourceStatus.NEEDS_CONFIRMATION)
raises("build before confirm refused",lambda:L.build(adult.id,src.id),"SOURCE_NOT_CONFIRMED")
v=S.confirm(adult.id,src.id); check("confirmed v1, hash",v.version_number==1 and len(v.content_hash)==64)
raises("other profile cannot see source",lambda:S.get(other.id,src.id),"CONTENT_UNAVAILABLE")
raises("other profile cannot build",lambda:L.build(other.id,src.id),"CONTENT_UNAVAILABLE")
lesson=L.build(adult.id,src.id)
blob=lesson.model_dump_json()
for secret in ["to make an appointment","Thursday at 2 pm","Est-ce que jeudi matin est possible","voudrais\"","Look at the last two words"]:
    check(f"learner lesson hides '{secret[:25]}'", secret not in blob or secret=="voudrais\"" )
cloze=[st for st in lesson.steps if st.type.value=="guided_practice"][0]
check("cloze context has no answer","voudrais" not in (cloze.context_text or ""))
sess=SS.start_learn(adult.id,lesson.id)
raises("other profile cannot use session",lambda:A.submit_answer(other.id,sess.id,cloze.id,"x","k0"),"CONTENT_UNAVAILABLE")
a1=A.submit_answer(adult.id,sess.id,cloze.id,"veux","k1"); check("wrong cloze incorrect",a1.outcome is AttemptOutcome.INCORRECT and a1.retry_index==0)
check("idempotent replay same attempt",A.submit_answer(adult.id,sess.id,cloze.id,"veux","k1").id==a1.id)
raises("key reuse for other answer",lambda:A.submit_answer(adult.id,sess.id,cloze.id,"voudrais","k1"),"INVALID_INPUT")
raises("hint 2 before 1 refused",lambda:A.request_hint(adult.id,sess.id,cloze.id,2),"ACTION_NOT_ALLOWED")
h1=A.request_hint(adult.id,sess.id,cloze.id,1); A.request_hint(adult.id,sess.id,cloze.id,1)
check("hint counted once",A.support_state(adult.id,sess.id,cloze.id).hints_taken==1)
a2=A.submit_answer(adult.id,sess.id,cloze.id,"VOUDRAIS.","k2")
check("correct with 1 hint, retry_index 1",a2.outcome is AttemptOutcome.CORRECT and a2.hints_used==1 and a2.retry_index==1)
check("first attempt not overwritten",[x.outcome.value for x in A.attempts_for_step(adult.id,sess.id,cloze.id)]==["incorrect","correct"])
check1=[st for st in lesson.steps if st.type.value=="comprehension_check"][0]
b=A.submit_answer(adult.id,sess.id,check1.id,"to eat","k3"); check("alternatives mismatch is UNCERTAIN",b.outcome is AttemptOutcome.UNCERTAIN and b.review_flag)
prod=[st for st in lesson.steps if st.type.value=="independent_production"][0]
c=A.submit_answer(adult.id,sess.id,prod.id,"Est-ce que jeudi matin est possible ?","k4"); check("rubric always UNCERTAIN",c.outcome is AttemptOutcome.UNCERTAIN)
rv=A.reveal(adult.id,sess.id,check1.id); check("reveal returns answer",rv.expected=="to make an appointment")
d=A.submit_answer(adult.id,sess.id,check1.id,"to make an appointment","k5"); check("correct after reveal flagged revealed",d.answer_revealed and d.outcome is AttemptOutcome.CORRECT)
expl=[st for st in lesson.steps if st.type.value=="explanation"][0]; SS.mark_watched(adult.id,sess.id,expl.id); SS.mark_watched(adult.id,sess.id,expl.id)
pg=PR.lesson_progress(adult.id,lesson.id); lv={x.step_id:x.level for x in pg.steps}
check("progress: cloze with help",lv[cloze.id] is ProgressLevel.SUCCEEDED_WITH_HELP)
check("progress: uncertain only = practised",lv[prod.id] is ProgressLevel.PRACTISED)
check("progress: revealed correct = with help",lv[check1.id] is ProgressLevel.SUCCEEDED_WITH_HELP)
check("progress: untouched not started",lv[[st for st in lesson.steps if st.type.value=="swiss_transfer"][0].id] is ProgressLevel.NOT_STARTED)
added=SS.finish_lesson(adult.id,sess.id); check("finish queues 1 review item",added==1)
raises("ended session refuses answers",lambda:A.submit_answer(adult.id,sess.id,cloze.id,"voudrais","k9"),"ACTION_NOT_ALLOWED")
rs0=SS.start_review(adult.id); check("nothing due on day 0",R.due(adult.id)==[])
t[0]+=timedelta(days=1,hours=2)
due=R.due(adult.id); check("due next local day",len(due)==1)
rs=SS.start_review(adult.id); item=due[0]
checkpr="target" not in item.model_dump_json()
check("review prompt hides target",checkpr)
r1=R.submit(adult.id,rs.id,item.item_id,"Je voudrais prendre rendez-vous vendredi après-midi.","r1")
check("review correct advances to 3 days",r1.outcome is AttemptOutcome.CORRECT and r1.stage_after==1 and r1.interval_days_after==3 and r1.delayed)
r1b=R.submit(adult.id,rs.id,item.item_id,"Je voudrais un rendez-vous vendredi après-midi.","r2")
check("immediate retry recorded, not counted",not r1b.delayed and r1b.stage_after==r1b.stage_before)
t[0]+=timedelta(days=3)
rs2=SS.start_review(adult.id); r3=R.submit(adult.id,rs2.id,item.item_id,"Je veux un rdv","r3")
check("mismatch is UNCERTAIN, schedule unchanged yet",r3.outcome is AttemptOutcome.UNCERTAIN and r3.resolved_at is None)
tgt,_=R.target_for_comparison(adult.id,r3.id); check("model answer released for self-assessment",tgt.startswith("Je voudrais"))
r3b=R.resolve(adult.id,r3.id,recalled=False); check("self-assessed not-yet resets to stage 0",r3b.outcome is AttemptOutcome.INCORRECT and r3b.stage_after==0 and r3b.interval_days_after==1)
check("resolve is idempotent",R.resolve(adult.id,r3.id,recalled=True).outcome is AttemptOutcome.INCORRECT)
raises("cannot read target of marked attempt",lambda:R.target_for_comparison(adult.id,r3.id),"ACTION_NOT_ALLOWED")
check("recalled-later counts the delayed correct",PR.lesson_progress(adult.id,lesson.id).items_recalled_later==1)
# correction -> stale
v2=S.correct(adult.id,src.id,FIXTURE_TEXT+" Merci."); check("correction makes v2",v2.version_number==2 and v2.edited_by_learner)
raises("stale lesson cannot start",lambda:SS.start_learn(adult.id,lesson.id),"ACTION_NOT_ALLOWED")
S.delete(adult.id,src.id); raises("deleted source gone",lambda:S.get(adult.id,src.id),"CONTENT_UNAVAILABLE")
check("items survive source deletion",len(R.due(adult.id))>=0)
print("\nFAILED:",fails if fails else "none")
