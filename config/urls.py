from django.contrib import admin
from django.urls import path, re_path
from learning import views as v
urlpatterns = [
    path("django-admin/",admin.site.urls),
    path("",v.page),re_path(r"^(?P<name>[a-z]+)\.html$",v.page),
    re_path(r"^(?P<folder>css|js)/(?P<name>[\w.-]+)$",v.asset),
    path("api/bootstrap.js",v.bootstrap),
    path("api/register",v.register),path("api/login",v.sign_in),path("api/logout",v.sign_out),
    path("api/learning",v.save_learning),path("api/progress",v.complete_topic),path("api/exams/start",v.start_exam),
    path("api/exams/<uuid:key>/answer",v.answer_exam),path("api/exams/<uuid:key>/finish",v.finish_exam),
    path("api/admin/students",v.create_student),path("api/admin/students/<int:pk>/edit",v.edit_student),path("api/admin/students/<int:pk>/toggle",v.student_status),path("api/admin/questions",v.import_questions),
    path("api/admin/lessons",v.add_lesson),path("api/admin/exams",v.create_exam),path("api/admin/exams/<str:key>/toggle",v.toggle_exam),
    path("api/plans",v.plan_request),path("api/admin/plans/<uuid:key>",v.plan_action),path("api/contact",v.contact),
    path("api/rooms",v.rooms),path("api/rooms/create",v.create_room),path("api/rooms/join",v.join_room),
    path("api/rooms/<uuid:key>/members",v.add_member),path("api/rooms/<uuid:key>/messages",v.send_message),
    path("api/messages/<uuid:key>/react",v.react),path("api/messages/<uuid:key>/vote",v.vote),path("api/media/<uuid:key>",v.media)
]
