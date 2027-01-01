import json, httpx
import pathlib
exec((pathlib.Path(__file__).parent / "good_def.py").read_text())
from bhaashekali.adapters.base import ChatMessage, LLMRequest
from bhaashekali.adapters.fake import FixtureLessonBuilder
from bhaashekali.adapters.llm_lesson_builder import LLMLessonBuilder
from bhaashekali.adapters.fake.lesson_builder import FIXTURE_TEXT
from bhaashekali.adapters.runpod import RunpodLLM
from bhaashekali.application.lesson_service import LessonService
from bhaashekali.application.profile_service import ProfileService
from bhaashekali.application.source_service import SourceService
from bhaashekali.bootstrap import build_providers
from bhaashekali.config import Settings
from bhaashekali.domain.errors import BhaasheKaliError
from bhaashekali.domain.profiles import LearnerMode
from bhaashekali.domain.sources import *
from bhaashekali.storage.database import Database
from bhaashekali.storage.migrations import upgrade_to_head
from pydantic import ValidationError
KEY="rpa_TESTKEY_NOT_REAL_123456789"
P=[0,0]
def check(n,c):
    P[0 if c else 1]+=1; print(("PASS " if c else "FAIL ")+n)
def code_of(fn):
    try: fn(); return None
    except BhaasheKaliError as e: return e.code.value
seen={}
def handler(req: httpx.Request):
    seen["url"]=str(req.url); seen["auth"]=req.headers.get("authorization"); seen["body"]=json.loads(req.content)
    m=seen.get("mode","ok")
    if m=="ok": return httpx.Response(200,json={"choices":[{"message":{"content":json.dumps(seen.get("lesson",GOOD))}}],"usage":{"prompt_tokens":11,"completion_tokens":7}})
    if m=="redirect": return httpx.Response(302,headers={"location":"https://evil.example/steal"})
    if m=="timeout": raise httpx.ReadTimeout("t")
    if m=="down": raise httpx.ConnectError("x")
    if m=="garbage": return httpx.Response(200,json={"nope":1})
    if m=="notext": return httpx.Response(200,json={"choices":[{"message":{"content":None}}]})
    return httpx.Response(int(m),text=f"body mentions {KEY}")
def mk(**kw): return RunpodLLM("gj4hqesc41vaos","Qwen/Qwen2.5-7B-Instruct",KEY,30,client=httpx.Client(transport=httpx.MockTransport(handler)),**kw)
llm=mk(); req=LLMRequest(messages=(ChatMessage(role="user",content="hi"),),json_schema={"type":"object"})
r=llm.generate(req)
check("posts to api.runpod.ai openai route",seen["url"]=="https://api.runpod.ai/v2/gj4hqesc41vaos/openai/v1/chat/completions")
check("bearer key sent",seen["auth"]==f"Bearer {KEY}")
check("json schema sent as response_format",seen["body"]["response_format"]["type"]=="json_schema" and seen["body"]["model"]=="Qwen/Qwen2.5-7B-Instruct")
check("content and token usage read",r.input_tokens==11 and r.output_tokens==7 and r.content.startswith("{"))
check("declared remote, not local",llm.capabilities.execution=="remote" and llm.capabilities.name.startswith("runpod:"))
for mode,exp in (("401","PROVIDER_NOT_CONFIGURED"),("403","PROVIDER_NOT_CONFIGURED"),("404","PROVIDER_NOT_CONFIGURED"),("429","PROVIDER_TIMEOUT"),("500","PROVIDER_TIMEOUT"),("502","PROVIDER_TIMEOUT"),("400","INTERNAL_ERROR"),("422","INTERNAL_ERROR"),("redirect","INTERNAL_ERROR"),("timeout","PROVIDER_TIMEOUT"),("down","PROVIDER_TIMEOUT"),("garbage","OUTPUT_INVALID"),("notext","OUTPUT_INVALID")):
    seen["mode"]=mode
    try: llm.generate(req); got=None; msg=""
    except BhaasheKaliError as e: got=e.code.value; msg=str(e)+repr(e.detail)
    check(f"{mode} -> {exp}, no key in message",got==exp and KEY not in msg)
seen["mode"]="ok"
for bad in ("../x","a b","abc","x"*50,"id/../../v2"):
    check(f"bad endpoint id refused: {bad[:12]!r}",code_of(lambda: RunpodLLM(bad,"m",KEY,30))=="PROVIDER_NOT_CONFIGURED")
check("empty key refused",code_of(lambda: RunpodLLM("gj4hqesc41vaos","m","  ",30))=="PROVIDER_NOT_CONFIGURED")
# settings guards
def S(**kw):
    try: return Settings(_env_file=None,**kw)
    except ValidationError as e: return e
good=dict(privacy_mode="hybrid",enabled_remote_providers=("runpod",),runpod_api_key=KEY,models={"llm_provider":"runpod","llm_model":"Qwen/Qwen2.5-7B-Instruct","runpod_endpoint_id":"gj4hqesc41vaos"})
ok=S(**good); check("good hybrid runpod settings accepted",isinstance(ok,Settings))
check("secret hidden in repr",KEY not in repr(ok) and KEY not in str(ok.model_dump()))
check("local mode + runpod refused",isinstance(S(**{**good,"privacy_mode":"local","enabled_remote_providers":()}),ValidationError))
check("runpod not named in enabled list refused",isinstance(S(**{**good,"enabled_remote_providers":()}),ValidationError))
check("missing key refused",isinstance(S(**{**good,"runpod_api_key":None}),ValidationError))
check("missing endpoint id refused",isinstance(S(**{**good,"models":{**good["models"],"runpod_endpoint_id":None}}),ValidationError))
check("missing model refused",isinstance(S(**{**good,"models":{**good["models"],"llm_model":None}}),ValidationError))
check("bad endpoint id in settings refused",isinstance(S(**{**good,"models":{**good["models"],"runpod_endpoint_id":"a/b"}}),ValidationError))
check("unknown remote provider refused",isinstance(S(privacy_mode="hybrid",enabled_remote_providers=("somecloud",)),ValidationError))
check("hybrid with fake models still allowed",isinstance(S(privacy_mode="hybrid",enabled_remote_providers=("runpod",)),Settings))
pr=build_providers(ok); check("factory builds runpod + llm builder",pr.llm.capabilities.execution=="remote" and type(pr.lesson_builder).__name__=="LLMLessonBuilder")
# child guard, end to end through the lesson service with a remote builder
db=Database.in_memory(); upgrade_to_head(db.engine); s=Settings(_env_file=None)
Pf=ProfileService(db); Sv=SourceService(db,s.limits)
adult=Pf.create(display_name="A",mode=LearnerMode.INDEPENDENT)
src=Sv.import_source(adult.id,SourceImportRequest(kind=SourceKind.LEARNER_NOTES,title="T",text=FIXTURE_TEXT,access_basis=AccessBasis.LEARNER_NOTES)); Sv.confirm(adult.id,src.id)
child=Pf.create(display_name="C",mode=LearnerMode.PLAY)
sc=Sv.install_prepared(child.id,SourceImportRequest(kind=SourceKind.LEARNER_NOTES,title="Prep",text=FIXTURE_TEXT,access_basis=AccessBasis.LEARNER_NOTES)); Sv.confirm(child.id,sc.id)
remote_llm=mk(); L=LessonService(db,LLMLessonBuilder(remote_llm,repair_attempts=1),s.learning,builder_is_remote=True)
les=L.build(adult.id,src.id); check("adult builds a lesson through the remote model",len(les.steps)==5)
leak=json.dumps(les.model_dump())
check("learner view has no answers or hints",'"expected"' not in leak and '"hints"' not in leak)
if True:
    sid=sc.id; seen.pop("url",None)
    check("child profile refused before any remote call",code_of(lambda: L.build(child.id,sid))=="ACTION_NOT_ALLOWED" and "url" not in seen)
    L2=LessonService(db,FixtureLessonBuilder(),s.learning,builder_is_remote=False)
    try: L2.build(child.id,sid); ok2=True
    except BhaasheKaliError: ok2=False
    check("child still builds from a local builder",ok2)
print(f"\n{P[0]} passed, {P[1]} failed")
