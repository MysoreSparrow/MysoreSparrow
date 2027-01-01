import json,httpx,glob
from bhaashekali.adapters.runpod import RunpodLLM
from bhaashekali.adapters.llm_lesson_builder import LLMLessonBuilder
from bhaashekali.adapters.fake.lesson_builder import FIXTURE_TEXT
from bhaashekali.application.profile_service import ProfileService
from bhaashekali.application.source_service import SourceService
from bhaashekali.adapters.base import LessonBuildRequest, LLMRequest, ChatMessage
from bhaashekali.config import Settings
from bhaashekali.domain.errors import BhaasheKaliError
from bhaashekali.domain.profiles import LearnerMode
from bhaashekali.domain.sources import *
from bhaashekali.storage.database import Database
from bhaashekali.storage.migrations import upgrade_to_head
from bhaashekali.storage.repositories import Store
P=[0,0]
def check(n,c): P[0 if c else 1]+=1; print(("PASS " if c else "FAIL ")+n)
db=Database.in_memory(); upgrade_to_head(db.engine); s=Settings(_env_file=None)
a=ProfileService(db).create(display_name="A",mode=LearnerMode.INDEPENDENT); S=SourceService(db,s.limits)
src=S.import_source(a.id,SourceImportRequest(kind=SourceKind.LEARNER_NOTES,title="T",text=FIXTURE_TEXT,access_basis=AccessBasis.LEARNER_NOTES)); S.confirm(a.id,src.id)
with db.session() as ses:
    st=Store(ses); v=st.latest_version(src.id); segs=st.segments_for(v.id)
req=LessonBuildRequest(version=v,segments=tuple(segs))
def replay(raw,repairs=0):
    sent=[]
    def h(r):
        sent.append(json.loads(r.content))
        if sent[-1].get("max_tokens")==4: return httpx.Response(200,json={"choices":[{"message":{"content":"ok"}}]})
        return httpx.Response(200,json={"choices":[{"message":{"content":raw}}]})
    llm=RunpodLLM("gj4hqesc41vaos","m","KEY",30,client=httpx.Client(transport=httpx.MockTransport(h)))
    try: LLMLessonBuilder(llm,repair_attempts=repairs).build(req); return None,sent
    except BhaasheKaliError as e: return str(e.detail),sent
# the real lesson accepted before these rules: step 1 and 2 were EXACT on meaning questions, no hints
raw=(__import__("pathlib").Path(__file__).parent.parent / "data" / "model_lesson_7b.json").read_text()
detail,sent=replay(raw)
check("real lesson with exact meaning keys is now rejected",detail is not None and "exact_without_blank" in detail)
check("real lesson with missing hints is now rejected",detail is not None and "missing_hint" in detail)
d2,sent2=replay(raw,1); note=sent2[-1]["messages"][-1]["content"]
check("repair note names step and gives the fix",'step 1: exact_without_blank' in note and 'accepted_alternatives' in note and 'hints' in note)
# a lesson that satisfies every rule is accepted
good=json.loads(raw)
for stp in good["steps"]:
    if stp["type"] in("comprehension_check",) : stp["grading"]="accepted_alternatives"; stp["accepted_alternatives"]=["an appointment"] if "want" in stp["prompt"] else ["is tuesday morning possible"]
    if stp["expected"] and not stp["hints"]: stp["hints"]=["Look at the sentence again."]
    if stp["type"] in("independent_production","swiss_transfer") and stp["grading"]=="exact": stp["grading"]="rubric"; stp["rubric"]=["uses the phrase"]
detail,_=replay(json.dumps(good)); check("fixed lesson accepted (or only unrelated issue): "+str(detail)[:120],detail is None or ("exact_without_blank" not in detail and "missing_hint" not in detail))
# warm-up behaviour
clock=[0.0]; calls=[]
def mk(handler,**kw):
    return RunpodLLM("gj4hqesc41vaos","m","KEY",30,client=httpx.Client(transport=httpx.MockTransport(handler)),clock=lambda: clock[0],**kw)
state={"fail":2}
def h2(r):
    b=json.loads(r.content); calls.append("ping" if b.get("max_tokens")==4 else "real")
    if b.get("max_tokens")==4 and state["fail"]>0: state["fail"]-=1; raise httpx.ReadTimeout("t")
    return httpx.Response(200,json={"choices":[{"message":{"content":"ok"}}]})
llm=mk(h2); r=llm.generate(LLMRequest(messages=(ChatMessage(role="user",content="x"),)))
check("cold: pings retried until ready, then one real request",calls==["ping","ping","ping","real"])
calls.clear(); clock[0]=10; llm.generate(LLMRequest(messages=(ChatMessage(role="user",content="x"),)))
check("warm (answered 10 s ago): no ping",calls==["real"])
calls.clear(); clock[0]=100; llm.generate(LLMRequest(messages=(ChatMessage(role="user",content="x"),)))
check("went cold again (100 s): pings first",calls==["ping","real"])
state["fail"]=99; calls.clear(); clock[0]=500
try: llm.generate(LLMRequest(messages=(ChatMessage(role="user",content="x"),))); code=None
except BhaasheKaliError as e: code=e.code.value
check("worker never ready: PROVIDER_TIMEOUT after 3 pings and the real request is never sent",code=="PROVIDER_TIMEOUT" and calls==["ping","ping","ping"])
def h3(r): return httpx.Response(401,text="no")
calls.clear(); llm3=mk(h3)
try: llm3.generate(LLMRequest(messages=(ChatMessage(role="user",content="x"),))); code=None
except BhaasheKaliError as e: code=e.code.value
check("bad key is not retried",code=="PROVIDER_NOT_CONFIGURED")
print(f"\n{P[0]} passed, {P[1]} failed")
