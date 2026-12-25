from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from .models import *
import json
import tempfile
from django.test import override_settings
from django.utils import timezone
from datetime import timedelta

class BackendTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_content",verbosity=0)
        cls.admin = get_user_model().objects.create_superuser("admin@example.com","admin@example.com","Admin-Test-923!")
    def post(self,c,path,data):
        return c.post("/api/"+path,json.dumps(data),content_type="application/json")
    def student(self,email):
        c=Client()
        r=self.post(c,"register",{"email":email,"name":"Test Student","password":"Test-Password-923!"})
        self.assertEqual(r.status_code,200,r.content)
        return c
    def test_auth_and_access(self):
        c=Client(enforce_csrf_checks=True)
        self.assertEqual(c.get("/dashboard.html").status_code,302)
        self.assertEqual(self.post(c,"register",{"email":"a@example.com","name":"A","password":"Test-Password-923!"}).status_code,403)
        c.get("/login.html")
        token=c.cookies["csrftoken"].value
        r=c.post("/api/register",json.dumps({"email":"a@example.com","name":"A","password":"Test-Password-923!"}),content_type="application/json",HTTP_X_CSRFTOKEN=token)
        self.assertEqual(r.status_code,200,r.content)
        self.assertEqual(c.get("/dashboard.html").status_code,200)
        self.assertEqual(c.get("/admin.html").status_code,403)
        self.assertIn(b"PROSTUTI_SERVER_STATE",c.get("/api/bootstrap.js").content)
        self.assertEqual(c.get("/js/state.js").status_code,200)
        self.assertEqual(c.get("/js/data.js").status_code,404)
        self.assertNotIn(b'"correct":',c.get("/api/bootstrap.js").content.split(b"window.PROSTUTI_SERVER_STATE")[0].split(b'"questions":')[1].split(b'"sampleCsv"')[0])
    def test_private_learning(self):
        a=self.student("a@example.com");b=self.student("b@example.com")
        key=Topic.objects.first().key
        r=self.post(a,"learning",{"bookmarks":[key],"notes":{key:"Private note"},"tasks":["t1"]})
        self.assertEqual(r.status_code,200)
        self.assertEqual(Bookmark.objects.count(),1)
        self.assertIn(b"Private note",a.get("/api/bootstrap.js").content)
        self.assertNotIn(b"Private note",b.get("/api/bootstrap.js").content)
    def test_exam_server_scoring_and_deadline(self):
        a=self.student("a@example.com");b=self.student("b@example.com")
        r=self.post(a,"exams/start",{"subject":"ict","count":2,"mode":"timed","title":"Test"})
        self.assertEqual(r.status_code,200,r.content)
        exam=r.json();self.assertNotIn("correct",exam["questions"][0])
        key=exam["id"];snapshot=Attempt.objects.get(key=key).questions
        self.assertEqual(self.post(b,f"exams/{key}/finish",{}).status_code,404)
        for q in snapshot:
            self.assertEqual(self.post(a,f"exams/{key}/answer",{"question":q["id"],"option":q["correct"]}).status_code,200)
        result=self.post(a,f"exams/{key}/finish",{"score":99}).json()
        self.assertEqual(result["history"]["score"],2)
        self.assertEqual(self.post(a,f"exams/{key}/finish",{}).json()["history"]["score"],2)
        second=self.post(a,"exams/start",{"subject":"ict","count":1,"mode":"timed","title":"Test"}).json()
        Attempt.objects.filter(key=second["id"]).update(started=timezone.now()-timedelta(hours=1))
        self.assertEqual(self.post(a,f'exams/{second["id"]}/answer',{"question":second["questions"][0]["id"],"option":0}).status_code,400)
    def test_group_access_chat_poll_media(self):
        a=self.student("a@example.com");b=self.student("b@example.com");c=self.student("c@example.com");d=self.student("d@example.com")
        room=self.post(a,"rooms/create",{"name":"Study","subject":"ICT","maxMembers":3}).json()
        key=room["id"]
        self.assertEqual(self.post(b,f"rooms/{key}/messages",{"text":"No access"}).status_code,404)
        self.assertEqual(self.post(b,"rooms/join",{"code":room["inviteCode"]}).status_code,200)
        self.post(c,"rooms/join",{"code":room["inviteCode"]})
        self.assertEqual(self.post(d,"rooms/join",{"code":room["inviteCode"]}).status_code,400)
        self.post(a,f"rooms/{key}/messages",{"text":"Hello"})
        self.assertEqual(b.get("/api/rooms").json()[0]["messages"][0]["text"],"Hello")
        result=self.post(a,f"rooms/{key}/messages",{"poll":{"question":"2+2?","options":["2","3","4","5"],"correct":2}}).json()
        mid=result["messages"][-1]["id"]
        self.assertNotIn("correct",result["messages"][-1]["mcq"])
        result=self.post(b,f"messages/{mid}/vote",{"option":2}).json()
        self.assertEqual(result["messages"][-1]["mcq"]["userVoted"],2)
        self.post(b,f"messages/{mid}/vote",{"option":1})
        self.assertEqual(Vote.objects.count(),1)
        with tempfile.TemporaryDirectory() as temp, override_settings(MEDIA_ROOT=temp):
            r=a.post(f"/api/rooms/{key}/messages",{"payload":json.dumps({"text":"PDF"}),"file":SimpleUploadedFile("test.pdf",b"%PDF-1.4 test",content_type="application/pdf")})
            self.assertEqual(r.status_code,200,r.content)
            url=r.json()["messages"][-1]["file"]["url"]
            self.assertEqual(b.get(url).status_code,200)
            self.assertEqual(d.get(url).status_code,404)
    def test_admin_plan_content_and_contact(self):
        c=self.student("a@example.com")
        admin=Client();admin.force_login(self.admin)
        r=self.post(c,"plans",{"plan":"Premium (মাসিক)","method":"bKash","phone":"01700000000","trxId":"TEST123"})
        self.assertEqual(r.status_code,200,r.content)
        key=r.json()["id"]
        self.assertEqual(self.post(c,f"admin/plans/{key}",{"status":"Verified"}).status_code,403)
        self.assertEqual(self.post(admin,f"admin/plans/{key}",{"status":"Verified"}).status_code,200)
        self.assertEqual(Profile.objects.get(user__email="a@example.com").plan,"Premium")
        r=self.post(admin,"admin/lessons",{"subject":"ict","title":"New lesson","summary":"Text"})
        self.assertEqual(r.status_code,200,r.content)
        self.assertIn(b"New lesson",c.get("/api/bootstrap.js").content)
        self.assertEqual(self.post(admin,"admin/questions",{"questions":[{"subject":"ict","chapter":"Chapter","topic":"Topic","question":"Question?","options":["A","B","C","D"],"correct":0,"explanation":"Explanation"}]}).status_code,200)
        self.assertEqual(self.post(c,"contact",{"name":"A","email":"a@example.com","topic":"Help","message":"Hello"}).status_code,200)
        self.assertEqual(Contact.objects.count(),1)

class DemoInputTests(TestCase):
    def post(self,c,path,data):
        return c.post("/api/"+path,json.dumps(data),content_type="application/json")
    def test_demo_seed_and_edit_input(self):
        call_command("seed_demo",verbosity=0)
        call_command("seed_demo",verbosity=0)
        User=get_user_model()
        self.assertEqual(User.objects.filter(is_staff=False).count(),5)
        self.assertEqual(Attempt.objects.count(),5)
        for name in ["Jim","Mahfuz","Ramisa","Jannatul","Naim"]:
            u=User.objects.get(first_name=name)
            self.assertTrue(u.check_password("DemoPass!2026"))
        student=Client();student.force_login(User.objects.get(first_name="Jim"))
        admin=Client();admin.force_login(User.objects.get(username="admin@prostuti.test"))
        payload={"name":"New Student","email":"new@prostuti.test","password":"New-Test-Pass!2026","classLevel":"HSC","board":"Dhaka","group":"Science"}
        self.assertEqual(self.post(student,"admin/students",payload).status_code,403)
        response=self.post(admin,"admin/students",payload)
        self.assertEqual(response.status_code,200,response.content)
        uid=response.json()["id"]
        response=self.post(admin,"admin/students/"+uid+"/edit",{**payload,"name":"Updated Student","password":""})
        self.assertEqual(response.status_code,200,response.content)
        self.assertEqual(User.objects.get(pk=uid).first_name,"Updated Student")
        self.assertTrue(User.objects.get(pk=uid).check_password(payload["password"]))
        self.assertEqual(self.post(admin,"admin/students",payload).status_code,400)
