from django.urls import path

from . import views

urlpatterns = [
    path("csrf", views.csrf),
    path("opportunities", views.opportunities),
    path("opportunities/<int:oid>", views.opportunity_detail),
    path("opportunities/<int:oid>/close", views.close_opportunity),
    path("brands", views.brands),
    path("brands/<int:bid>", views.brand_detail),
    path("brands/<int:bid>/agreements", views.new_version),
    path("brands/<int:bid>/opportunities", views.create_opportunity),
    path("agreements/<int:aid>", views.edit_agreement),
    path("agreements/<int:aid>/publish", views.publish_agreement),
    path("contributors", views.contributors),
    path("contributors/<int:cid>", views.contributor_detail),
    path("optins", views.opt_in),
    path("optins/<int:oid>/withdraw", views.withdraw),
    path("contributions", views.contribute),
    path("contributions/<int:cid>/decide", views.decide),
    path("contributions/<int:cid>/paid", views.mark_paid),
]
