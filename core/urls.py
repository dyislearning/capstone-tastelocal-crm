from django.urls import path
from django.views.generic import RedirectView

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('discover/', views.discover, name='discover'),
    # Vendor portal routes must come before vendor/<slug>/ to avoid "dashboard" being treated as a slug
    path('vendor-portal/login/', views.VendorLoginView.as_view(), name='vendor_login'),
    path('vendor-portal/dashboard/', views.vendor_dashboard, name='vendor_dashboard'),
    path('vendor-portal/profile/', views.vendor_profile_update, name='vendor_profile_update'),
    path('vendor-portal/booking/<int:booking_id>/action/', views.vendor_booking_action, name='vendor_booking_action'),
    path('vendor/login/', RedirectView.as_view(url='/vendor-portal/login/', permanent=False)),
    path('vendor/dashboard/', RedirectView.as_view(url='/vendor-portal/dashboard/', permanent=False)),
    path('itinerary/', views.itinerary_planner, name='itinerary_planner'),
    path('itinerary/quick-start/', views.itinerary_quick_start, name='itinerary_quick_start'),
    path('itinerary/ai/', views.itinerary_ai, name='itinerary_ai'),
    path('itinerary/regenerate/', views.itinerary_regenerate, name='itinerary_regenerate'),
    path('itinerary/email/', views.itinerary_email, name='itinerary_email'),
    path('booking/confirmation/<int:booking_id>/', views.booking_confirmation, name='booking_confirmation'),
    path('booking/status/<uuid:token>/', views.booking_status, name='booking_status'),
    path('booking/review/<uuid:token>/', views.leave_review, name='leave_review'),
    path('booking/cancel/<uuid:token>/', views.cancel_booking, name='cancel_booking'),
    path('vendor/<slug:slug>/book/', views.book_vendor, name='book_vendor'),
    path('vendor/<slug:slug>/', views.vendor_detail, name='vendor_detail'),
    path('api/location/', views.api_save_location, name='api_save_location'),
    path('api/nearby/', views.api_nearby, name='api_nearby'),
    path('api/translate/', views.api_translate, name='api_translate'),
    path('privacy/', views.privacy_policy, name='privacy_policy'),
    path('terms/', views.terms_of_use, name='terms_of_use'),
]