# from django.urls import path
# from . import views

# app_name = "chatbot"

# urlpatterns = [
#     path("", views.home, name="home"),
#     path("csrf/", views.csrf, name="csrf"),

#     path("api/load_project/", views.load_project, name="load_project"),
#     path("api/fix_bug/", views.fix_bug, name="fix_bug"),
#     path("api/projects/", views.projects, name="projects"),
# ]

# from django.urls import path
# from . import views

# app_name = "chatbot"

# urlpatterns = [
#     # Background job endpoints (API)
#     path("api/fix_bug/", views.start_fix_job, name="start_fix_job"),
#     path("api/job_status/<str:job_id>/", views.job_status, name="job_status"),

#     # Project management endpoints
#     path("api/load_project/", views.load_project, name="load_project"),
#     path("api/projects/", views.projects, name="projects"),
# ]


# chatbot/urls.py
from django.urls import path
from . import views

app_name = "chatbot"

urlpatterns = [
    # API endpoints
    path("api/fix_bug/", views.start_fix_job, name="start_fix_job"),
    path("api/job_status/<str:job_id>/", views.job_status, name="job_status"),
    path("api/load_project/", views.load_project, name="load_project"),
    path("api/projects/", views.projects, name="projects"),

    # Dev/debug
    path("api/list_jobs/", views.list_jobs, name="list_jobs"),
]