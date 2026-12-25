import json, random, secrets, uuid, mimetypes
from datetime import timedelta
from functools import wraps
from pathlib import Path
from django.conf import settings
from django.contrib.auth import authenticate, login, logout, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError, ObjectDoesNotExist
from django.core.validators import validate_email
from django.db import transaction, IntegrityError
from django.http import JsonResponse, HttpResponse, FileResponse, Http404
from django.http.response import HttpResponseBase
from django.shortcuts import redirect
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from .models import *

User = get_user_model()
FRONT = settings.BASE_DIR/"frontend"
SEED = json.loads((Path(__file__).parent/"seed.json").read_text(encoding="utf8"))
PUBLIC = {"index","about","books","contact","login","pricing","privacy","terms"}
PAGES = PUBLIC | {"admin","dashboard","subjects","lesson","exam","bookmarks","discussion","onboarding"}

def clean(value, limit=200, required=True):
    value = str(value or "").strip()
    if (required and not value) or len(value)>limit or any(c in value for c in '<>"'):
        raise ValueError("Invalid text, length or unsupported characters (<, >, double quote).")
    return value

def body(request):
    if request.content_type != "application/json": raise ValueError("JSON required.")
    result = json.loads(request.body)
    if not isinstance(result,dict): raise ValueError("Object required.")
    return result

def endpoint(method="POST", role="user"):
    def decorator(fn):
        @wraps(fn)
        def wrapped(request,*args,**kwargs):
            if request.method != method: return JsonResponse({"error":"Method not allowed."},status=405)
            if role!="public" and not request.user.is_authenticated: return JsonResponse({"error":"Please log in."},status=401)
            if role=="admin" and not request.user.is_staff: return JsonResponse({"error":"Admin access only."},status=403)
            try:
                result=fn(request,*args,**kwargs)
                return result if isinstance(result,HttpResponseBase) else JsonResponse(result or {"ok":True},safe=not isinstance(result,list))
            except (ValueError,TypeError,KeyError,ValidationError,IntegrityError) as e:
                return JsonResponse({"error":str(e)},status=400)
            except ObjectDoesNotExist:
                return JsonResponse({"error":"Record not found or access denied."},status=404)
        return wrapped
    return decorator

@ensure_csrf_cookie
def page(request, name="index"):
    if name not in PAGES: raise Http404
    if name not in PUBLIC and not request.user.is_authenticated: return redirect("/login.html")
    if name=="admin" and not request.user.is_staff: return HttpResponse("Administrator access required. <a href='/login.html'>Login</a>",status=403)
    return HttpResponse((FRONT/(name+".html")).read_text(encoding="utf8"),content_type="text/html; charset=utf-8")

def asset(request, folder, name):
    if folder not in {"css","js"} or "/" in name or not name.endswith("."+folder):
        raise Http404
    p=FRONT/folder/name
    if not p.is_file(): raise Http404
    return FileResponse(p.open("rb"),content_type="text/css" if folder=="css" else "application/javascript")

def display_name(u): return u.first_name or u.email or u.username
def profile(u):
    p=Profile.objects.get_or_create(user=u)[0]
    if p.plan_expires and p.plan_expires<=timezone.now():
        p.plan="Free";p.plan_expires=None;p.save(update_fields=["plan","plan_expires"])
    return p
def room_limit(u):
    plan=profile(u).plan
    limit={"Free":1,"Standard":3}.get(plan)
    if limit is not None and u.study_rooms.count()>=limit and not u.is_staff: raise ValueError("Your plan has reached its study group limit.")
def user_json(u):
    p=profile(u)
    return {"id":str(u.pk),"name":display_name(u),"email":u.email or u.username,"classLevel":p.class_level,"board":p.board,"group":p.group,"plan":p.plan,"streak":0,"loggedIn":True,"isAdmin":u.is_staff}
def qjson(q, reveal=False):
    d={"id":q.key,"subject":q.subject.key,"chapter":q.chapter,"topic":q.topic,"difficulty":q.difficulty,"question":q.question,"options":q.options}
    if reveal: d.update(correct=q.correct,explanation=q.explanation)
    return d
def exam_json(e): return {"id":e.key,"title":e.title,"subject":e.subject.key,"chapter":e.chapter,"topic":e.topic,"questions":e.question_count,"duration":e.duration,"published":e.published}
def attempt_json(a):
    total=len(a.questions); seconds=min(a.duration_seconds,max(0,int((a.finished-a.started).total_seconds())))
    return {"id":str(a.key),"title":a.title,"subject":a.subject.upper(),"date":timezone.localtime(a.finished).strftime("%d %b %Y"),"score":a.score,"total":total,"percent":round(a.score/total*100) if total else 0,"durationUsed":f"{seconds//60:02d}:{seconds%60:02d}"}
def student_json(u):
    p=profile(u)
    return {"id":str(u.pk),"name":display_name(u),"email":u.email or u.username,"classLevel":p.class_level,"board":p.board,"group":p.group,"plan":p.plan,"status":"Active" if u.is_active else "Suspended"}
def plan_json(p):
    return {"id":str(p.key),"studentName":display_name(p.user),"email":p.user.email,"plan":p.plan,"method":p.method,"phone":p.phone,"trxId":p.trx_id,"amount":"৳"+str(p.amount),"status":p.status,"date":timezone.localtime(p.created).strftime("%d %b %Y")}
def msg_json(m,u):
    d={"id":str(m.key),"senderId":str(m.sender_id),"senderName":display_name(m.sender),"text":m.text,"time":timezone.localtime(m.created).strftime("%H:%M"),"reactions":{}}
    for r in m.reactions.all(): d["reactions"][r.emoji]=d["reactions"].get(r.emoji,0)+1
    if m.reply_to: d["replyTo"]={"senderName":display_name(m.reply_to.sender),"text":m.reply_to.text[:60]}
    if m.attachment:
        url="/api/media/"+str(m.key)
        if m.file_type.startswith(("image/","video/")):
            d.update(mediaType=m.file_type.split("/")[0],mediaUrl=url,mediaName=m.file_name)
        else: d["file"]={"name":m.file_name,"size":f"{m.attachment.size//1024+1} KB","url":url}
    if m.poll:
        p=dict(m.poll); counts=[0]*4
        for vote in m.votes.all():
            counts[vote.option]+=1
            if vote.user_id==u.pk: p["userVoted"]=vote.option
        p["votes"]=counts
        if "userVoted" not in p: p.pop("correct",None)
        d["mcq"]=p
    return d
def room_json(r,u):
    members=[{"id":str(m.pk),"name":display_name(m),"role":"গ্রুপ লিডার" if m.pk==r.owner_id else "সদস্য","avatar":display_name(m)[:1],"color":"","online":m.pk==u.pk,"isMe":m.pk==u.pk} for m in r.members.all()]
    return {"id":str(r.key),"name":r.name,"subject":r.subject,"maxMembers":r.capacity,"inviteCode":r.invite,"members":members,"messages":[msg_json(m,u) for m in list(r.messages.select_related("sender","reply_to__sender").prefetch_related("reactions","votes").order_by("-created")[:100])[::-1]]}
def rooms_for(u): return [room_json(r,u) for r in u.study_rooms.all().order_by("-id")]
def subjects_json(u):
    def progress(s):
        all_topics=Topic.objects.filter(chapter__subject=s); count=all_topics.count()
        completed=LessonProgress.objects.filter(user=u,topic__in=all_topics).count() if u.is_authenticated else 0
        return round(completed/count*100) if count else 0
    return [{**s.data,"id":s.key,"progress":progress(s),"chapters":[{**c.data,"id":c.key,"topics":[{**t.data,"id":t.key} for t in c.topics.all()]} for c in s.chapters.all()]} for s in Subject.objects.all()]

@ensure_csrf_cookie
def bootstrap(request):
    u=request.user
    data={"subjects":subjects_json(u),"oneShotBooks":SEED["oneShotBooks"],"questions":[qjson(q,u.is_authenticated and u.is_staff) for q in Question.objects.select_related("subject")],"sampleCsv":SEED["sampleCsv"] if u.is_authenticated and u.is_staff else ""}
    st={"theme":"light","user":{"name":"Guest","email":"","classLevel":"HSC","board":"","group":"","plan":"Free","streak":0,"loggedIn":False,"isAdmin":False},"bookmarks":[],"notes":{},"tasks":[],"examHistory":[],"customQuestions":[],"rooms":[],"adminStudents":[],"adminExams":[],"planRequests":[]}
    if u.is_authenticated:
        p=profile(u)
        st.update(completedTopics=list(LessonProgress.objects.filter(user=u).values_list("topic__key",flat=True)),user=user_json(u),bookmarks=list(Bookmark.objects.filter(user=u).values_list("topic__key",flat=True)),notes={n.topic.key:n.text for n in Note.objects.filter(user=u).select_related("topic")},tasks=[{**t,"done":t["id"] in p.completed_tasks} for t in SEED["initialTasks"]],examHistory=[attempt_json(a) for a in Attempt.objects.filter(user=u,finished__isnull=False).order_by("-finished")],rooms=rooms_for(u),adminExams=[exam_json(e) for e in Exam.objects.filter(published=True).select_related("subject")])
        if u.is_staff:
            st.update(adminStudents=[student_json(s) for s in User.objects.filter(is_staff=False)],adminExams=[exam_json(e) for e in Exam.objects.all().select_related("subject")],planRequests=[plan_json(x) for x in PlanRequest.objects.select_related("user").order_by("-created")])
    r=HttpResponse("window.PROSTUTI_DATA="+json.dumps(data,ensure_ascii=True)+";window.PROSTUTI_SERVER_STATE="+json.dumps(st,ensure_ascii=True)+";",content_type="application/javascript")
    r["Cache-Control"]="no-store, private"
    return r

@endpoint(role="public")
def register(request):
    d=body(request); email=clean(d.get("email"),150).lower(); validate_email(email)
    name=clean(d.get("name"),100); pwd=str(d.get("password") or "")
    validate_password(pwd)
    with transaction.atomic():
        u=User.objects.create_user(username=email,email=email,password=pwd,first_name=name)
        profile(u)
    login(request,u)
    return user_json(u)

@endpoint(role="public")
def sign_in(request):
    d=body(request)
    u=authenticate(request,username=str(d.get("email","")).strip().lower(),password=d.get("password",""))
    if not u: return JsonResponse({"error":"Invalid email/password or suspended account."},status=401)
    login(request,u)
    return user_json(u)

@endpoint()
def sign_out(request):
    logout(request)

@endpoint()
@transaction.atomic
def save_learning(request):
    d=body(request); u=request.user;p=profile(u)
    if "profile" in d:
        a=d["profile"]; u.first_name=clean(a.get("name"),100); u.save(update_fields=["first_name"])
        p.class_level=clean(a.get("classLevel"),30);p.board=clean(a.get("board"),80);p.group=clean(a.get("group"),80)
    if "bookmarks" in d:
        keys=d["bookmarks"]; topics=Topic.objects.filter(key__in=keys)
        Bookmark.objects.filter(user=u).exclude(topic__key__in=keys).delete()
        for t in topics: Bookmark.objects.get_or_create(user=u,topic=t)
    if "notes" in d:
        notes=d["notes"]
        if not isinstance(notes,dict): raise ValueError("Invalid notes.")
        for t in Topic.objects.filter(key__in=notes):
            Note.objects.update_or_create(user=u,topic=t,defaults={"text":clean(notes[t.key],5000,False)})
    if "tasks" in d: p.completed_tasks=[t["id"] for t in SEED["initialTasks"] if t["id"] in d["tasks"]]
    p.save()
    return {"ok":True}

@endpoint()
def start_exam(request):
    d=body(request); key=d.get("subject","all"); mode=d.get("mode","timed")
    if mode not in ("timed","practice"): raise ValueError("Invalid mode.")
    count=int(d.get("count",10)); duration=None;title=clean(d.get("title","MCQ"),200)
    if d.get("examId"):
        e=Exam.objects.get(key=d["examId"],published=True);key=e.subject.key;count=e.question_count;duration=e.duration*60;title=e.title;mode="timed"
    if mode=="timed" and profile(request.user).plan=="Free" and not request.user.is_staff and Attempt.objects.filter(user=request.user,mode="timed",started__date=timezone.localdate()).count()>=2: raise ValueError("Free plan: two timed quizzes per day.")
    pool=Question.objects.select_related("subject")
    if key!="all": pool=pool.filter(subject__key=key)
    pool=list(pool)
    if not pool or count<1: raise ValueError("No questions available for this subject.")
    qs=[qjson(q,True) for q in random.sample(pool,min(count,len(pool),100))]
    a=Attempt.objects.create(user=request.user,title=title,subject=key,mode=mode,questions=qs,duration_seconds=duration or len(qs)*60)
    return {"id":str(a.key),"title":title,"subject":key,"mode":mode,"duration":a.duration_seconds,"questions":[{k:v for k,v in q.items() if k not in ("correct","explanation")} for q in qs]}

@endpoint()
@transaction.atomic
def answer_exam(request,key):
    a=Attempt.objects.select_for_update().get(key=key,user=request.user,finished__isnull=True)
    if timezone.now()>a.started+timedelta(seconds=a.duration_seconds): raise ValueError("Time is up. Submit the exam.")
    d=body(request); q=next((q for q in a.questions if q["id"]==d.get("question")),None)
    opt=d.get("option")
    if q is None or type(opt)!=int or not 0<=opt<4: raise ValueError("Invalid answer.")
    a.answers[q["id"]]=opt;a.save(update_fields=["answers"])
    return {"correct":q["correct"],"explanation":q["explanation"]} if a.mode=="practice" else {"ok":True}

@endpoint()
@transaction.atomic
def finish_exam(request,key):
    a=Attempt.objects.select_for_update().get(key=key,user=request.user)
    if a.finished is None:
        a.score=sum(a.answers.get(q["id"])==q["correct"] for q in a.questions);a.finished=timezone.now();a.save(update_fields=["score","finished"])
    return {"history":attempt_json(a),"questions":a.questions,"answers":a.answers}

@endpoint(role="admin")
def student_status(request,pk):
    u=User.objects.get(pk=pk,is_staff=False); u.is_active=not u.is_active;u.save(update_fields=["is_active"]);return student_json(u)

@endpoint(role="admin")
@transaction.atomic
def import_questions(request):
    rows=body(request).get("questions")
    if not isinstance(rows,list) or not 1<=len(rows)<=200: raise ValueError("Import 1–200 rows.")
    for q in rows:
        options=q["options"]
        if len(options)!=4 or type(q["correct"])!=int or not 0<=q["correct"]<=3: raise ValueError("Invalid MCQ.")
        Question.objects.create(key=uuid.uuid4().hex,subject=Subject.objects.get(key=q["subject"]),chapter=clean(q["chapter"]),topic=clean(q["topic"]),question=clean(q["question"],2000),options=[clean(o,500) for o in options],correct=q["correct"],explanation=clean(q.get("explanation"),3000,False))
    return {"count":len(rows)}

@endpoint(role="admin")
def add_lesson(request):
    d=body(request);s=Subject.objects.get(key=d["subject"]); title=clean(d["title"]); text=clean(d.get("summary"),6000,False);key="topic-"+uuid.uuid4().hex
    c,_=Chapter.objects.get_or_create(key=s.key+"-custom",defaults={"subject":s,"data":{"number":"＋","title":"নতুন পাঠ","duration":""}})
    Topic.objects.create(chapter=c,key=key,data={"id":key,"title":title,"duration":"নিজের গতিতে","hasPdf":False,"pdfName":"","summary":text,"body":[text],"callout":text,"formula":"—","examples":[],"oneShotPoints":[text],"quickCheck":{"question":"এই পাঠে নতুন MCQ এখনো যোগ করা হয়নি।","options":["পাঠ পড়েছি"],"correct":0,"explanation":"প্রশ্নব্যাংক থেকে পরীক্ষা দিন।"}})
    return {"id":key}

@endpoint(role="admin")
def create_exam(request):
    d=body(request);s=Subject.objects.get(key=d["subject"]);count=int(d["questions"]);duration=int(d["duration"])
    if not 1<=count<=Question.objects.filter(subject=s).count() or not 1<=duration<=180: raise ValueError("Question count exceeds the available bank, or invalid duration.")
    e=Exam.objects.create(key=uuid.uuid4().hex,subject=s,title=clean(d["title"]),chapter=clean(d.get("chapter"),200,False),topic="অধ্যায়ভিত্তিক",question_count=count,duration=duration,published=True)
    return exam_json(e)

@endpoint(role="admin")
def toggle_exam(request,key):
    e=Exam.objects.get(key=key);e.published=not e.published;e.save(update_fields=["published"]);return exam_json(e)

@endpoint()
def plan_request(request):
    d=body(request); plan=clean(d["plan"],50);method=d["method"]
    prices={"Standard (মাসিক)":199,"Standard (বার্ষিক)":1990,"Premium (মাসিক)":299,"Premium (বার্ষিক)":2990}
    if plan not in prices or method not in ("bKash","Nagad"): raise ValueError("Invalid plan or payment method.")
    p=PlanRequest.objects.create(user=request.user,plan=plan,method=method,phone=clean(d["phone"],30),trx_id=clean(d["trxId"],100).upper(),amount=prices[plan])
    return plan_json(p)

@endpoint(role="admin")
@transaction.atomic
def plan_action(request,key):
    p=PlanRequest.objects.select_for_update().get(key=key,status="Pending");status=body(request)["status"]
    if status not in ("Verified","Rejected"): raise ValueError("Invalid action.")
    p.status=status;p.save(update_fields=["status"])
    if status=="Verified":
        prof=profile(p.user);prof.plan=p.plan.split(" ")[0];prof.plan_expires=timezone.now()+timedelta(days=365 if "বার্ষিক" in p.plan else 30);prof.save(update_fields=["plan","plan_expires"])
    return plan_json(p)

@endpoint(role="public")
def contact(request):
    d=body(request);email=clean(d["email"],150);validate_email(email)
    Contact.objects.create(name=clean(d["name"],100),email=email,topic=clean(d["topic"],150),message=clean(d["message"],5000))

def own_room(u,key): return Room.objects.get(key=key,members=u)
@endpoint(method="GET")
def rooms(request): return rooms_for(request.user)
@endpoint()
@transaction.atomic
def create_room(request):
    room_limit(request.user)
    d=body(request);cap=int(d["maxMembers"])
    if cap not in (3,4): raise ValueError("Room must hold 3 or 4 members.")
    r=Room.objects.create(owner=request.user,name=clean(d["name"],100),subject=clean(d["subject"],100),capacity=cap,invite=secrets.token_hex(6).upper())
    Membership.objects.create(room=r,user=request.user)
    return room_json(r,request.user)
@endpoint()
@transaction.atomic
def join_room(request):
    r=Room.objects.select_for_update().get(invite=str(body(request)["code"]).strip().upper())
    if r.members.filter(pk=request.user.pk).exists(): return room_json(r,request.user)
    if r.members.count()>=r.capacity: raise ValueError("Room is full.")
    room_limit(request.user)
    Membership.objects.create(room=r,user=request.user)
    return room_json(r,request.user)
@endpoint()
@transaction.atomic
def add_member(request,key):
    r=Room.objects.select_for_update().get(key=key,owner=request.user)
    u=User.objects.get(email__iexact=body(request)["email"],is_active=True)
    if not r.members.filter(pk=u.pk).exists():
        if r.members.count()>=r.capacity: raise ValueError("Room is full.")
        room_limit(u)
        Membership.objects.create(room=r,user=u)
    return room_json(r,request.user)
@endpoint()
def send_message(request,key):
    r=own_room(request.user,key)
    d=json.loads(request.POST.get("payload","{}")) if request.content_type=="multipart/form-data" else body(request)
    text=clean(d.get("text"),5000,False); poll=d.get("poll"); f=request.FILES.get("file")
    if not text and not poll and not f: raise ValueError("Empty message.")
    if poll:
        if len(poll["options"])!=4 or type(poll["correct"])!=int or not 0<=poll["correct"]<=3:raise ValueError("Invalid poll.")
        poll={"question":clean(poll["question"],1000),"options":[clean(o,500) for o in poll["options"]],"correct":poll["correct"]}
    reply=Message.objects.get(room=r,key=d["reply"]) if d.get("reply") else None
    m=Message(room=r,sender=request.user,text=text,poll=poll,reply_to=reply)
    if f:
        allowed={"image/jpeg":(".jpg",".jpeg"),"image/png":(".png",),"image/webp":(".webp",),"video/mp4":(".mp4",),"video/webm":(".webm",),"application/pdf":(".pdf",)}
        mime=f.content_type; ext=Path(f.name).suffix.lower()
        if f.size>10*1024*1024 or mime not in allowed or ext not in allowed[mime]: raise ValueError("Only JPG, PNG, WebP, MP4, WebM or PDF up to 10 MB.")
        m.file_name=clean(Path(f.name).name,200);m.file_type=mime;m.attachment.save(uuid.uuid4().hex+ext,f,save=False)
    m.save();return room_json(r,request.user)
@endpoint()
def react(request,key):
    m=Message.objects.get(key=key,room__members=request.user)
    emoji=body(request)["emoji"]
    if emoji not in ("👍","❤️","🎉","😊"): raise ValueError("Unsupported reaction.")
    r,created=Reaction.objects.get_or_create(message=m,user=request.user,emoji=emoji)
    if not created:r.delete()
    return room_json(m.room,request.user)
@endpoint()
def vote(request,key):
    m=Message.objects.get(key=key,room__members=request.user)
    opt=body(request)["option"]
    if not m.poll or type(opt)!=int or not 0<=opt<=3:raise ValueError("Invalid vote.")
    Vote.objects.get_or_create(message=m,user=request.user,defaults={"option":opt})
    return room_json(m.room,request.user)

@endpoint(method="GET")
def media(request,key):
    m=Message.objects.get(key=key,room__members=request.user)
    if not m.attachment: raise Http404
    r=FileResponse(m.attachment.open("rb"),content_type=m.file_type,as_attachment=m.file_type=="application/pdf",filename=m.file_name)
    r["Cache-Control"]="private, no-store";return r

@endpoint()
def complete_topic(request):
    t=Topic.objects.get(key=body(request)["topic"])
    LessonProgress.objects.get_or_create(user=request.user,topic=t)

@endpoint(role="admin")
@transaction.atomic
def create_student(request):
    d=body(request)
    email=clean(d["email"],150).lower(); validate_email(email)
    name=clean(d["name"],100); password=str(d["password"])
    validate_password(password)
    u=User.objects.create_user(username=email,email=email,first_name=name,password=password)
    p=profile(u)
    p.class_level=clean(d.get("classLevel","HSC"),30)
    p.board=clean(d.get("board","ঢাকা বোর্ড"),80)
    p.group=clean(d.get("group","বিজ্ঞান"),80)
    p.save()
    return student_json(u)

@endpoint(role="admin")
@transaction.atomic
def edit_student(request,pk):
    u=User.objects.get(pk=pk,is_staff=False)
    d=body(request); email=clean(d["email"],150).lower();validate_email(email)
    u.first_name=clean(d["name"],100);u.email=email;u.username=email
    if d.get("password"):
        validate_password(d["password"]); u.set_password(d["password"])
    u.save()
    p=profile(u); p.class_level=clean(d["classLevel"],30);p.board=clean(d["board"],80);p.group=clean(d["group"],80)
    p.save()
    return student_json(u)
