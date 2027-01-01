import base64, json, tempfile, pathlib, wave, io, httpx
from bhaashekali.adapters.gemini import GeminiSTT, GeminiTTS, sniff_audio_type
from bhaashekali.adapters.fake import FixtureLessonBuilder, FakeSTT, FakeTTS
from bhaashekali.adapters.fake.lesson_builder import FIXTURE_TEXT
from bhaashekali.application.lesson_service import LessonService
from bhaashekali.application.profile_service import ProfileService
from bhaashekali.application.source_service import SourceService
from bhaashekali.application.speech_service import SpeechService
from bhaashekali.config import Settings
from bhaashekali.domain.contracts import Language
from bhaashekali.domain.errors import BhaasheKaliError
from bhaashekali.domain.profiles import LearnerMode
from bhaashekali.domain.sources import *
from bhaashekali.storage.database import Database
from bhaashekali.storage.migrations import upgrade_to_head
P=[0,0]
def check(n,c): P[0 if c else 1]+=1; print(("PASS " if c else "FAIL ")+n)
def code(fn):
    try: fn(); return None
    except BhaasheKaliError as e: return e.code.value
KEY="AIzaSECRETSECRETSECRET"; sent=[]
def handler(status=200, body=None):
    def h(r):
        sent.append(r); 
        if callable(body): return httpx.Response(status, json=body(json.loads(r.content)))
        return httpx.Response(status, json=body)
    return h
def cl(h): return httpx.Client(transport=httpx.MockTransport(h))
pcm=b"\x01\x00"*2400
tts_ok={"candidates":[{"content":{"parts":[{"inlineData":{"mimeType":"audio/L16;codec=pcm;rate=24000","data":base64.b64encode(pcm).decode()}}]}}]}
T=lambda h,**k: GeminiTTS(KEY,"gemini-2.5-flash-preview-tts","Kore",client=cl(h),**k)
S=lambda h: GeminiSTT(KEY,"gemini-2.5-flash",client=cl(h))
r=T(handler(200,tts_ok)).synthesize("Bonjour",Language.FRENCH)
w=wave.open(io.BytesIO(r.audio)); check("tts: valid 24 kHz mono 16-bit wav",(w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getnframes())==(24000,1,2,2400) and r.mime_type=="audio/wav")
req=sent[-1]; body=json.loads(req.content)
check("tts: key in header only, right model url",req.headers["x-goog-api-key"]==KEY and KEY not in str(req.url) and str(req.url).endswith("/models/gemini-2.5-flash-preview-tts:generateContent"))
check("tts: asks for audio with the chosen voice",body["generationConfig"]["responseModalities"]==["AUDIO"] and body["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"]=="Kore")
check("tts: Kannada refused, no request",code(lambda: T(handler(200,tts_ok)).synthesize("ನಮಸ್ಕಾರ",Language.KANNADA))=="UNSUPPORTED_LANGUAGE")
check("tts: blank text refused",code(lambda: T(handler(200,tts_ok)).synthesize("  ",Language.FRENCH))=="INVALID_INPUT")
for st,exp in ((401,"PROVIDER_NOT_CONFIGURED"),(403,"PROVIDER_NOT_CONFIGURED"),(404,"PROVIDER_NOT_CONFIGURED"),(429,"PROVIDER_TIMEOUT"),(503,"PROVIDER_TIMEOUT"),(400,"INTERNAL_ERROR")):
    try: T(handler(st,{"error":{"message":KEY}})).synthesize("Bonjour",Language.FRENCH); c=None; m=""
    except BhaasheKaliError as e: c=e.code.value; m=str(e)+str(e.detail)
    check(f"tts: HTTP {st} -> {exp}, key never in message",c==exp and KEY not in m)
check("tts: no audio -> OUTPUT_INVALID",code(lambda: T(handler(200,{"candidates":[{"content":{"parts":[{"text":"hi"}]}}]})).synthesize("a",Language.FRENCH))=="OUTPUT_INVALID")
check("tts: bad base64 -> OUTPUT_INVALID",code(lambda: T(handler(200,{"candidates":[{"content":{"parts":[{"inlineData":{"data":"@@@"}}]}}]})).synthesize("a",Language.FRENCH))=="OUTPUT_INVALID")
check("tts: empty key refused",code(lambda: GeminiTTS("  ","m","v"))=="PROVIDER_NOT_CONFIGURED")
def stt_ok(text): return {"candidates":[{"content":{"parts":[{"text":text}]}}]}
wav=b"RIFF"+b"\x10"*200
s=S(handler(200,stt_ok(" Bonjour, je voudrais un rendez-vous. ")))
res=s.transcribe(wav,Language.FRENCH); b=json.loads(sent[-1].content)
check("stt: text returned trimmed",res.text=="Bonjour, je voudrais un rendez-vous." and res.language is Language.FRENCH)
check("stt: wav sent inline with mime, temperature 0, prompt forbids correcting",b["contents"][0]["parts"][1]["inlineData"]["mimeType"]=="audio/wav" and b["generationConfig"]["temperature"]==0 and "no corrections" in b["contents"][0]["parts"][0]["text"])
n=len(sent); check("stt: silence never sent",code(lambda: S(handler(200,stt_ok("x"))).transcribe(b"\x00"*500,Language.FRENCH))=="AUDIO_EMPTY" and len(sent)==n)
check("stt: NO_SPEECH -> AUDIO_EMPTY",code(lambda: S(handler(200,stt_ok("NO_SPEECH"))).transcribe(wav,Language.FRENCH))=="AUDIO_EMPTY")
check("stt: blank text -> AUDIO_EMPTY",code(lambda: S(handler(200,stt_ok("  "))).transcribe(wav,Language.FRENCH))=="AUDIO_EMPTY")
check("stt: Kannada refused",code(lambda: S(handler(200,stt_ok("x"))).transcribe(wav,Language.KANNADA))=="UNSUPPORTED_LANGUAGE")
check("sniff: wav, ogg, webm, mp3",[sniff_audio_type(x) for x in (b"RIFFxx",b"OggSxx",b"\x1a\x45\xdf\xa3x",b"ID3x")]==["audio/wav","audio/ogg","audio/webm","audio/mp3"])
# ---- service
db=Database.in_memory(); upgrade_to_head(db.engine); st=Settings(_env_file=None); d=pathlib.Path(tempfile.mkdtemp())
Pf=ProfileService(db); adult=Pf.create(display_name="A",mode=LearnerMode.INDEPENDENT); child=Pf.create(display_name="C",mode=LearnerMode.PLAY)
Sv=SourceService(db,st.limits); L=LessonService(db,FixtureLessonBuilder(),st.learning)
def mk(pid,prep=False):
    r=SourceImportRequest(kind=SourceKind.LEARNER_NOTES,title="T",text=FIXTURE_TEXT,access_basis=AccessBasis.LEARNER_NOTES)
    x=(Sv.install_prepared if prep else Sv.import_source)(pid,r); Sv.confirm(pid,x.id); return L.build(pid,x.id)
la=mk(adult.id); lc=mk(child.id,True)
calls=[]
def hh(r):
    calls.append(json.loads(r.content)); return httpx.Response(200,json=tts_ok if "responseModalities" in calls[-1].get("generationConfig",{}) else stt_ok("Bonjour"))
real=SpeechService(db,L,S(hh),T(hh),d/"c")
check("adult can listen and speak",real.features(adult.id)==(True,True))
check("child gets no cloud voice",real.features(child.id)==(False,False))
fake=SpeechService(db,L,FakeSTT(),FakeTTS(),d/"f")
check("fake providers offer nothing",fake.features(adult.id)==(False,False))
check("child: say refused before any request",code(lambda: real.say(child.id,lc.id,0))=="ACTION_NOT_ALLOWED" and not calls)
check("child: listen refused before any request",code(lambda: real.listen(child.id,wav))=="ACTION_NOT_ALLOWED" and not calls)
sp=real.say(adult.id,la.id,0); step0=L.learner_lesson(adult.id,la.id).steps[0]
check("say speaks exactly the text the learner sees",calls[-1]["contents"][0]["parts"][0]["text"]==step0.context_text and sp.mime_type=="audio/wav")
n=len(calls); real.say(adult.id,la.id,0); check("second play comes from the cache (no request)",len(calls)==n and any((d/"c").glob("*.wav")))
check("step with no French text: refused",any(code(lambda i=i: real.say(adult.id,la.id,i))=="INVALID_INPUT" for i in range(len(L.learner_lesson(adult.id,la.id).steps))))
check("bad index refused",code(lambda: real.say(adult.id,la.id,99))=="INVALID_INPUT")
check("other profile cannot use my lesson",code(lambda: real.say(child.id,la.id,0)) is not None)
check("listen returns text",real.listen(adult.id,wav)=="Bonjour")
check("huge recording refused",code(lambda: real.listen(adult.id,b"RIFF"+b"x"*(9*1024*1024)))=="INVALID_INPUT")
check("empty recording refused",code(lambda: real.listen(adult.id,b""))=="INVALID_INPUT")
check("nothing but tts-cache written to disk",[p.name for p in d.iterdir()]==["c"])
# ---- settings
def bad(**kw):
    try: Settings(_env_file=None,**kw); return False
    except Exception: return True
M={"stt_provider":"gemini","stt_model":"gemini-2.5-flash","tts_provider":"gemini","tts_voice":"Kore"}
check("gemini needs hybrid",bad(models=M,enabled_remote_providers=("gemini",),gemini_api_key="k"))
check("gemini must be enabled by name",bad(privacy_mode="hybrid",models=M,gemini_api_key="k"))
check("gemini needs a key",bad(privacy_mode="hybrid",models=M,enabled_remote_providers=("gemini",)))
ok=Settings(_env_file=None,privacy_mode="hybrid",models=M,enabled_remote_providers=("gemini",),gemini_api_key="k"); check("fully configured gemini accepted",ok.models.tts_provider=="gemini")
from bhaashekali.bootstrap import build_providers
pv=build_providers(ok); check("bootstrap builds remote gemini providers",pv.tts.capabilities.execution=="remote" and pv.stt.capabilities.kind=="stt")
print(f"\n{P[0]} passed, {P[1]} failed")
