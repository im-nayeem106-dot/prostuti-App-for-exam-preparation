from django.contrib import admin
from . import models
for name in ["Profile","Subject","Chapter","Topic","Bookmark","Note","Question","Exam","Attempt","Room","Membership","Message","Reaction","Vote","PlanRequest","Contact","LessonProgress"]:
    admin.site.register(getattr(models,name))
