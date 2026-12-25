from django.db import models
from django.conf import settings
import uuid

User = settings.AUTH_USER_MODEL

class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    class_level = models.CharField(max_length=30, default="HSC")
    board = models.CharField(max_length=80, default="ঢাকা বোর্ড")
    group = models.CharField(max_length=80, default="বিজ্ঞান")
    plan = models.CharField(max_length=20, default="Free")
    completed_tasks = models.JSONField(default=list, blank=True)
    plan_expires = models.DateTimeField(null=True, blank=True)

class Subject(models.Model):
    key = models.CharField(max_length=100, unique=True)
    data = models.JSONField(default=dict)
    def __str__(self): return self.key

class Chapter(models.Model):
    subject = models.ForeignKey(Subject, related_name="chapters", on_delete=models.CASCADE)
    key = models.CharField(max_length=100, unique=True)
    data = models.JSONField(default=dict)
    def __str__(self): return self.data.get("title", self.key)

class Topic(models.Model):
    chapter = models.ForeignKey(Chapter, related_name="topics", on_delete=models.CASCADE)
    key = models.CharField(max_length=100, unique=True)
    data = models.JSONField(default=dict)
    def __str__(self): return self.data.get("title", self.key)

class Bookmark(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["user","topic"], name="unique_bookmark")]

class Note(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE)
    text = models.TextField(blank=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["user","topic"], name="unique_note")]

class Question(models.Model):
    key = models.CharField(max_length=100, unique=True)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    chapter = models.CharField(max_length=200)
    topic = models.CharField(max_length=200)
    question = models.TextField()
    options = models.JSONField()
    correct = models.PositiveSmallIntegerField()
    explanation = models.TextField(blank=True)
    difficulty = models.CharField(max_length=30, default="মাধ্যম")
    def __str__(self): return self.question[:70]

class Exam(models.Model):
    key = models.CharField(max_length=100, unique=True)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    chapter = models.CharField(max_length=200, blank=True)
    topic = models.CharField(max_length=200, blank=True)
    question_count = models.PositiveIntegerField(default=10)
    duration = models.PositiveIntegerField(default=10)
    published = models.BooleanField(default=False)
    def __str__(self): return self.title

class Attempt(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    title = models.CharField(max_length=200)
    subject = models.CharField(max_length=100)
    mode = models.CharField(max_length=10)
    questions = models.JSONField() # Server-owned snapshot; correct answers never in timed start response.
    answers = models.JSONField(default=dict)
    duration_seconds = models.PositiveIntegerField()
    started = models.DateTimeField(auto_now_add=True)
    finished = models.DateTimeField(null=True, blank=True)
    score = models.PositiveIntegerField(default=0)

class Room(models.Model):
    key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    subject = models.CharField(max_length=100)
    capacity = models.PositiveSmallIntegerField(default=4)
    invite = models.CharField(max_length=40, unique=True)
    members = models.ManyToManyField(User, related_name="study_rooms", through="Membership")
    def __str__(self): return self.name

class Membership(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    joined = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["room","user"], name="unique_room_member")]

class Message(models.Model):
    key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    room = models.ForeignKey(Room, related_name="messages", on_delete=models.CASCADE)
    sender = models.ForeignKey(User, on_delete=models.CASCADE)
    text = models.TextField(blank=True)
    reply_to = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL)
    poll = models.JSONField(null=True, blank=True)
    attachment = models.FileField(upload_to="chat/%Y/%m/", blank=True)
    file_name = models.CharField(max_length=200, blank=True)
    file_type = models.CharField(max_length=60, blank=True)
    created = models.DateTimeField(auto_now_add=True)

class Reaction(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="reactions")
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    emoji = models.CharField(max_length=10)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["message","user","emoji"], name="unique_reaction")]

class Vote(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="votes")
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    option = models.PositiveSmallIntegerField()
    class Meta:
        constraints = [models.UniqueConstraint(fields=["message","user"], name="one_vote_per_poll")]

class PlanRequest(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    plan = models.CharField(max_length=50)
    method = models.CharField(max_length=10)
    phone = models.CharField(max_length=30)
    trx_id = models.CharField(max_length=100, unique=True)
    amount = models.PositiveIntegerField()
    status = models.CharField(max_length=12, default="Pending")
    created = models.DateTimeField(auto_now_add=True)

class Contact(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField()
    topic = models.CharField(max_length=150)
    message = models.TextField()
    created = models.DateTimeField(auto_now_add=True)

class LessonProgress(models.Model):
    user = models.ForeignKey(User,on_delete=models.CASCADE)
    topic = models.ForeignKey(Topic,on_delete=models.CASCADE)
    completed_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["user","topic"],name="unique_completed_topic")]
