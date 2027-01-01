import json, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer
from bhaashekali.adapters.llm_lesson_builder import LLMLessonBuilder
from bhaashekali.adapters.ollama import OllamaLLM
from bhaashekali.adapters.base import LessonBuildRequest
from bhaashekali.adapters.fake.lesson_builder import FIXTURE_TEXT
from bhaashekali.application.lesson_service import LessonService
from bhaashekali.application.profile_service import ProfileService
from bhaashekali.application.source_service import SourceService
from bhaashekali.config import Settings
from bhaashekali.domain.errors import BhaasheKaliError
from bhaashekali.domain.profiles import LearnerMode
from bhaashekali.domain.sources import *
from bhaashekali.storage.database import Database
from bhaashekali.storage.migrations import upgrade_to_head

GOOD={"objective":"Ask for an appointment and confirm a day.","prerequisites":["greetings"],"difficulty":"a1","steps":[
 {"type":"comprehension_check","prompt":"What does the speaker want?","sentence":1,"context":"Bonjour, je voudrais prendre rendez-vous.","expected":"to make an appointment","accepted_alternatives":["an appointment","book an appointment"],"grading":"accepted_alternatives","rationale":"prendre rendez-vous = make an appointment","hints":["Look at the last two words."],"help_kn":"ಭೇಟಿ ಎಂದರೆ rendez-vous"},
 {"type":"explanation","prompt":"Polite requests","sentence":1,"explanation":"Je voudrais is a polite way to ask for something."},
 {"type":"guided_practice","prompt":"Complete the sentence.","sentence":1,"context":"Bonjour, je ________ prendre rendez-vous.","expected":"voudrais","grading":"exact","rationale":"polite request pattern","hints":["The polite way to say I would like."]},
 {"type":"independent_production","prompt":"Ask whether Thursday morning is possible.","sentence":2,"expected":"Est-ce que jeudi matin est possible ?","grading":"rubric","rubric":["names Thursday","asks if possible"],"rationale":"reuse the pattern","hints":["Reuse sentence two."]},
 {"type":"swiss_transfer","prompt":"A régie proposes a time in this invented scene. What time?","context":"« Jeudi à quatorze heures, ça vous convient ? »","explanation":"Invented scene, not a real office.","expected":"Thursday at 2 pm","accepted_alternatives":["Thursday 2pm"],"grading":"accepted_alternatives","rationale":"quatorze heures is 14:00","hints":["quatorze is fourteen"]}],
 "review_items":[{"skill_id":"polite_request","prompt":"Ask politely for an appointment on Friday.","target":"Je voudrais prendre rendez-vous vendredi.","accepted_alternatives":[]}]}
FULL={"sentence":None,"context":None,"explanation":None,"expected":None,"accepted_alternatives":[],"grading":None,"rubric":[],"rationale":None,"hints":[]}
for st in GOOD["steps"]:
    st.pop("help_kn",None); st.pop("help_en",None)
    for k,v in FULL.items(): st.setdefault(k,v)
for r in GOOD["review_items"]: r.setdefault("accepted_alternatives",[])
import copy
LEAK=copy.deepcopy(GOOD); LEAK["steps"][2]["context"]="Bonjour, je voudrais prendre rendez-vous."   # answer in the cloze
state={"queue":[], "calls":0, "mode":"queue"}
class H(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_POST(self):
        state["calls"]+=1
        self.rfile.read(int(self.headers.get("content-length",0)))
        if state["mode"]=="404": self.send_response(404); self.end_headers(); return
        if state["mode"]=="slow": time.sleep(3)
        body=state["queue"].pop(0) if state["queue"] else state["default"]
        out=json.dumps({"message":{"role":"assistant","content":body},"prompt_eval_count":11,"eval_count":22}).encode()
        self.send_response(200); self.send_header("content-type","application/json"); self.end_headers(); self.wfile.write(out)
srv=HTTPServer(("127.0.0.1",0),H); port=srv.server_address[1]; threading.Thread(target=srv.serve_forever,daemon=True).start()
host=f"http://127.0.0.1:{port}"
fails=[]
def check(n,c):
    print(("PASS " if c else "FAIL ")+n); 
    if not c: fails.append(n)
def code_of(fn):
    try: fn(); return None
    except BhaasheKaliError as e: return e.code.value

s=Settings(_env_file=None); db=Database.in_memory(); upgrade_to_head(db.engine)
P=ProfileService(db); S=SourceService(db,s.limits)
adult=P.create(display_name="A",mode=LearnerMode.INDEPENDENT)
src=S.import_source(adult.id,SourceImportRequest(kind=SourceKind.LEARNER_NOTES,title="T",text=FIXTURE_TEXT,access_basis=AccessBasis.LEARNER_NOTES)); S.confirm(adult.id,src.id)
def lessons(llm): return LessonService(db,LLMLessonBuilder(llm,repair_attempts=1),s.learning)
llm=OllamaLLM(host,"stub-model",timeout_seconds=1.0)

state["default"]=json.dumps(GOOD)
L=lessons(llm); les=L.build(adult.id,src.id); blob=les.model_dump_json()
check("good output builds a lesson",len(les.steps)==5 and state["calls"]==1)
check("learner view has no answers/hints",not any(x in blob for x in ["to make an appointment","voudrais\"","Thursday at 2 pm","Look at the last two words"]))
check("ids/positions assigned by code",[x.position for x in les.steps]==[1,2,3,4,5] and all(len(x.id)==32 for x in les.steps))
check("source steps anchored",les.steps[0].source_refs and les.steps[2].source_refs)
check("model-written help is not accepted (none stored)",all(not x.help for x in les.steps))

state["calls"]=0; state["queue"]=[json.dumps(LEAK)]; state["default"]=json.dumps(GOOD)
les2=L.build(adult.id,src.id); check("leaking output repaired in one retry",state["calls"]==2 and len(L.list(adult.id))==2)
state["calls"]=0; state["queue"]=["not json at all"]
L.build(adult.id,src.id); check("bad json repaired in one retry",state["calls"]==2)
state["calls"]=0; state["queue"]=[]; state["default"]=json.dumps(LEAK)
before=len(L.list(adult.id))
check("persistent leak -> OUTPUT_INVALID",code_of(lambda:L.build(adult.id,src.id))=="OUTPUT_INVALID" and state["calls"]==2)
check("nothing stored on failure",len(L.list(adult.id))==before)
state["default"]=json.dumps({**GOOD,"steps":[{**FULL,"type":"guided_practice","prompt":"x","sentence":1}]})
check("missing answer key rejected",code_of(lambda:L.build(adult.id,src.id))=="OUTPUT_INVALID")

state["mode"]="404"; check("model not pulled -> PROVIDER_NOT_CONFIGURED",code_of(lambda:L.build(adult.id,src.id))=="PROVIDER_NOT_CONFIGURED")
state["mode"]="slow"; state["default"]=json.dumps(GOOD)
check("timeout -> PROVIDER_TIMEOUT",code_of(lambda:L.build(adult.id,src.id))=="PROVIDER_TIMEOUT")
dead=OllamaLLM("http://127.0.0.1:9","m",timeout_seconds=1.0)
check("server down -> PROVIDER_NOT_CONFIGURED",code_of(lambda:lessons(dead).build(adult.id,src.id))=="PROVIDER_NOT_CONFIGURED")

from pydantic import ValidationError
def bad(**kw):
    try: Settings(_env_file=None,**kw); return False
    except ValidationError: return True
check("ollama without model refused",bad(models={"llm_provider":"ollama"}))
check("local mode + remote ollama host refused",bad(models={"llm_provider":"ollama","llm_model":"m","ollama_host":"http://10.0.0.5:11434"}))
check("ollama + loopback accepted",not bad(models={"llm_provider":"ollama","llm_model":"m"}))
from bhaashekali.bootstrap import build_providers
check("factory builds ollama + llm builder",build_providers(Settings(_env_file=None,models={"llm_provider":"ollama","llm_model":"m"})).lesson_builder.name=="llm:ollama:m")
print("\nFAILED:",fails or "none")
