import tempfile, pathlib, httpx
from fastapi.testclient import TestClient
from bhaashekali.config import Settings
from bhaashekali.main import create_app
from bhaashekali import auth as A
P=[0,0]
def check(n,c): P[0 if c else 1]+=1; print(("PASS " if c else "FAIL ")+n)
d=pathlib.Path(tempfile.mkdtemp())
s=Settings(_env_file=None,data_dir=d,auth_password="correct horse battery")
c=TestClient(create_app(s),follow_redirects=False,base_url="http://127.0.0.1:7860")
r=c.get("/"); check("home redirects to login when signed out",r.status_code==303 and r.headers["location"]=="/login")
check("login page served",c.get("/login").status_code==200 and b"Household password" in c.get("/login").content)
check("health/live stays public",c.get("/health/live").status_code==200)
check("api call without login is 401",c.post("/gradio_api/queue/join",json={}).status_code==401)
check("readiness needs login",c.get("/health/ready").status_code in (303,))
r=c.post("/login",data={"password":"wrong"}); check("wrong password 401",r.status_code==401 and "set-cookie" not in r.headers)
r=c.post("/login",data={"password":"correct horse battery"}); check("right password 303 + cookie",r.status_code==303 and "bk_session=" in r.headers["set-cookie"] and "HttpOnly" in r.headers["set-cookie"] and "Secure" not in r.headers["set-cookie"])
check("signed in: app loads",c.get("/").status_code==200 and b"gradio" in c.get("/").content.lower())
tok=r.headers["set-cookie"].split("bk_session=")[1].split(";")[0]
c2=TestClient(create_app(s),follow_redirects=False); c2.cookies.set("bk_session",tok[:-2]+"xx")
check("tampered cookie rejected",c2.get("/").status_code==303)
c2.cookies.set("bk_session","garbage"); check("garbage cookie rejected",c2.get("/").status_code==303)
r=c.post("/logout"); check("logout clears cookie",r.status_code==303 and "Max-Age=0" in r.headers["set-cookie"])
c.cookies.clear(); check("after logout redirected",c.get("/").status_code==303)
# rate limit
c3=TestClient(create_app(Settings(_env_file=None,data_dir=d,auth_password="correct horse battery")),follow_redirects=False)
codes=[c3.post("/login",data={"password":"x"}).status_code for _ in range(6)]
check("5 wrong passwords then locked (429)",codes==[401]*5+[429]); 
r=c3.post("/login",data={"password":"correct horse battery"}); check("locked even for the right password",r.status_code==429 and "retry-after" in r.headers)
# hash route, key reuse, password change logs out
h=A.hash_password("another long password")
s2=Settings(_env_file=None,data_dir=d,auth_password_hash=h)
c4=TestClient(create_app(s2),follow_redirects=False); r=c4.post("/login",data={"password":"another long password"}); check("hash config works",r.status_code==303)
c4.cookies.set("bk_session",tok); check("cookie from old password invalid after change",c4.get("/").status_code==303)
# settings guards
for kw,name in (({"server":{"host":"0.0.0.0","allow_lan_bind":True}},"non-loopback needs login"),({"auth_password":"short"},"short password refused")):
    try: Settings(_env_file=None,data_dir=d,**kw); ok=False
    except Exception: ok=True
    check(name,ok)
s3=Settings(_env_file=None,data_dir=d,auth_password="correct horse battery",server={"host":"0.0.0.0","allow_lan_bind":True})
c5=TestClient(create_app(s3),follow_redirects=False); r=c5.post("/login",data={"password":"correct horse battery"}); check("Secure cookie when exposed","Secure" in r.headers["set-cookie"])
check("open app still fine on loopback without password",TestClient(create_app(Settings(_env_file=None,data_dir=d))).get("/").status_code==200)
print(f"\n{P[0]} passed, {P[1]} failed")
