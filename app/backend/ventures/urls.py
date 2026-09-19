from django.urls import path

from . import views

urlpatterns = [
    path("csrf", views.csrf),
    path("ventures", views.ventures),
    path("ventures/<int:vid>", views.venture_detail),
    path("ventures/<int:vid>/briefs", views.create_brief),
    path("ventures/<int:vid>/conceptions", views.add_conception),
    path("ventures/<int:vid>/charter", views.put_charter),
    path("ventures/<int:vid>/tasks", views.create_task),
    path("ventures/<int:vid>/tiers", views.create_tier),
    path("ventures/<int:vid>/sales", views.record_sale),
    path("briefs/<int:bid>/evidence", views.add_evidence),
    path("briefs/<int:bid>/probes", views.create_probe),
    path("probes/<int:pid>", views.edit_probe),
    path("probes/<int:pid>/lock", views.lock_probe),
    path("probes/<int:pid>/results", views.record_result),
    path("tasks/<int:tid>/yaml", views.task_yaml),
    path("tiers/<int:tier_id>/publish", views.publish_tier),
    path("price-floor", views.price_floor),
]
