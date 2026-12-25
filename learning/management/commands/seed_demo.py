"""Populate a new local demonstration database with fictional student records."""
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.core.management import call_command
from django.db import transaction
from django.utils import timezone
from learning.models import *
from learning.views import qjson

STUDENTS = [
    ("Jim","jim","HSC","ঢাকা বোর্ড","বিজ্ঞান","Free"),
    ("Mahfuz","mahfuz","HSC","চট্টগ্রাম বোর্ড","বিজ্ঞান","Standard"),
    ("Ramisa","ramisa","HSC","ঢাকা বোর্ড","ব্যবসায় শিক্ষা","Premium"),
    ("Jannatul","jannatul","HSC","রাজশাহী বোর্ড","মানবিক","Free"),
    ("Naim","naim","HSC","সিলেট বোর্ড","বিজ্ঞান","Standard"),
]
PASSWORD="DemoPass!2026"

class Command(BaseCommand):
    help="Create fictional demo data once. Never resets existing accounts."
    @transaction.atomic
    def handle(self,*args,**options):
        call_command("seed_content")
        User=get_user_model()
        users={}
        now=timezone.now()
        for i,(name,key,class_level,board,group,plan) in enumerate(STUDENTS):
            email=key+"@prostuti.test"
            u,created=User.objects.get_or_create(username=email,defaults={"first_name":name,"email":email})
            if created:
                u.set_password(PASSWORD);u.save()
            users[key]=u
            Profile.objects.get_or_create(user=u,defaults={"class_level":class_level,"board":board,"group":group,"plan":plan,"plan_expires":now+timedelta(days=30) if plan!="Free" else None,"completed_tasks":["t1"] if i%2 else []})
            topic=Topic.objects.order_by("id")[i%Topic.objects.count()]
            Bookmark.objects.get_or_create(user=u,topic=topic)
            Note.objects.get_or_create(user=u,topic=topic,defaults={"text":f"{name}'s demo revision note."})
            LessonProgress.objects.get_or_create(user=u,topic=topic)
            questions=[qjson(q,True) for q in Question.objects.filter(subject__key="ict").order_by("id")[:3]]
            title="Demo ICT practice"
            if questions and not Attempt.objects.filter(user=u,title=title).exists():
                answers={q["id"]:q["correct"] if j<=i%3 else (q["correct"]+1)%4 for j,q in enumerate(questions)}
                a=Attempt.objects.create(user=u,title=title,subject="ict",mode="practice",questions=questions,answers=answers,duration_seconds=180,score=sum(answers[q["id"]]==q["correct"] for q in questions))
                Attempt.objects.filter(pk=a.pk).update(started=now-timedelta(days=1,seconds=90),finished=now-timedelta(days=1))
        admin,created=User.objects.get_or_create(username="admin@prostuti.test",defaults={"email":"admin@prostuti.test","first_name":"Demo Admin","is_staff":True,"is_superuser":True})
        if created: admin.set_password(PASSWORD);admin.save()
        Profile.objects.get_or_create(user=admin)
        for room_name,owner,member_keys,code in [("ICT Study Room","jim",["jim","mahfuz","ramisa"],"DEMO-ICT-01"),("English Study Room","jannatul",["jannatul","naim","ramisa"],"DEMO-ENG-01")]:
            r,created=Room.objects.get_or_create(invite=code,defaults={"owner":users[owner],"name":room_name,"subject":"ICT" if owner=="jim" else "English","capacity":4})
            if created:
                for k in member_keys: Membership.objects.create(room=r,user=users[k])
                Message.objects.create(room=r,sender=users[owner],text="Welcome to our demo study group!")
                Message.objects.create(room=r,sender=users[member_keys[1]],text="Let us practice MCQ together.")
        PlanRequest.objects.get_or_create(trx_id="DEMO-TRX-JIM",defaults={"user":users["jim"],"plan":"Standard (মাসিক)","method":"bKash","phone":"DEMO-0001","amount":199,"status":"Pending"})
        PlanRequest.objects.get_or_create(trx_id="DEMO-TRX-RAMISA",defaults={"user":users["ramisa"],"plan":"Premium (মাসিক)","method":"Nagad","phone":"DEMO-0002","amount":299,"status":"Verified"})
        self.stdout.write(self.style.SUCCESS("Demo accounts: Jim, Mahfuz, Ramisa, Jannatul, Naim and Demo Admin. Local demo password: "+PASSWORD))
