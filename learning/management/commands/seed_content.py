import json
from pathlib import Path
from django.core.management.base import BaseCommand
from django.db import transaction
from learning.models import Subject, Chapter, Topic, Question, Exam

class Command(BaseCommand):
    help = "Import the original project's educational content (not fake users or results)."
    @transaction.atomic
    def handle(self, *args, **options):
        data = json.loads((Path(__file__).resolve().parents[2]/"seed.json").read_text(encoding="utf8"))
        for item in data["subjects"]:
            s,_=Subject.objects.get_or_create(key=item["id"],defaults={"data":{k:v for k,v in item.items() if k!="chapters"}})
            for ch in item["chapters"]:
                c,_=Chapter.objects.get_or_create(key=ch["id"],defaults={"subject":s,"data":{k:v for k,v in ch.items() if k!="topics"}})
                for t in ch["topics"]:
                    Topic.objects.get_or_create(key=t["id"],defaults={"chapter":c,"data":t})
        for q in data["questions"]:
            Question.objects.get_or_create(key=q["id"],defaults={"subject":Subject.objects.get(key=q["subject"]),**{k:q[k] for k in ["chapter","topic","question","options","correct","explanation","difficulty"]}})
        mapping={"ict":"ict","বাংলা":"bangla","english":"english","physics":"physics","পদার্থবিজ্ঞান":"physics"}
        for e in data["adminExams"]:
            key=mapping.get(e["subject"].lower())
            if key:
                Exam.objects.get_or_create(key=e["id"],defaults={"subject":Subject.objects.get(key=key),"title":e["title"],"chapter":e["chapter"],"topic":e["topic"],"question_count": min(e["questions"],Question.objects.filter(subject__key=key).count()),"duration":e["duration"],"published":e["published"]})
        self.stdout.write(self.style.SUCCESS("Educational content imported. Create accounts separately."))
