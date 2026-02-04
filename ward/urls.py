from django.urls import path
from django.contrib.auth import views as auth_views
from . import views
from .forms import EmailLoginForm

urlpatterns = [
    # Public Pages
    path('', views.home, name='home'),
    path('ward/<int:ward_id>/', views.ward_detail, name='ward_detail'),
    
    # Admin Pages
    path('dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('add-ward/', views.add_ward, name='add_ward'),
    path('ward/<int:ward_id>/add-bed/', views.add_bed, name='add_bed'),
    
    # Action URLs
    path('admit/<int:bed_id>/', views.admit_patient, name='admit_patient'),
    
    # --- THIS WAS MISSING ---
    path('discharge/<int:bed_id>/', views.discharge_patient, name='discharge_patient'),

    # ward/urls.py

# Add these lines inside urlpatterns = [ ... ]
    path('about/', views.about_us, name='about_us'),
    path('contact/', views.contact_us, name='contact_us'),
    path('departments/', views.our_departments, name='our_departments'),
    path('specialists/', views.our_doctors, name='our_doctors'),
    # ------------------------

    path('signup/', views.signup, name='signup'),
    path('login/', auth_views.LoginView.as_view(
        template_name='login.html',
        authentication_form=EmailLoginForm 
    ), name='login'),    path('logout/', auth_views.LogoutView.as_view(), name='logout'),

    path('ward/edit/<int:ward_id>/', views.edit_ward, name='edit_ward'),
    path('bed/edit/<int:bed_id>/', views.edit_bed, name='edit_bed'),

    path('profile/', views.profile, name='profile'),
    
    path('bill/<int:booking_id>/', views.bill_receipt, name='bill_receipt'),
    path('profile/edit/', views.edit_profile, name='edit_profile'),
    path('bed_detail/<int:bed_id>/', views.bed_detail, name='bed_detail'),
    path('ward/<int:ward_id>/add_bulk/', views.bulk_add_beds, name='bulk_add_beds'),

   # In urls.py
    path('ward/<int:ward_id>/delete_beds/', views.delete_all_beds, name='delete_all_beds'),
    path('invoice/<int:booking_id>/pdf/', views.download_invoice_pdf, name='download_invoice_pdf'),

    path('bulk_reserve/', views.bulk_reserve, name='bulk_reserve'),
    path('complete_booking/<int:booking_id>/', views.complete_booking, name='complete_booking'),
    path('transfer/<int:booking_id>/', views.transfer_patient, name='transfer_patient'),
    path('add_doctor/', views.add_doctor, name='add_doctor'),


    
    path('doctor/dashboard/', views.doctor_dashboard, name='doctor_dashboard'),
    path('login/', views.custom_login, name='login'),
    # ward/urls.py

# Replace 'add_doctor' with these:
    path('doctors/', views.manage_doctors, name='manage_doctors'), # New Dashboard
    path('doctors/edit/<int:doctor_id>/', views.edit_doctor, name='edit_doctor'),
    path('doctors/delete/<int:doctor_id>/', views.delete_doctor, name='delete_doctor'),
    # ward/urls.py
    path('doctor/chart/<int:booking_id>/', views.patient_chart, name='patient_chart'),
    path('doctor/leave/', views.doctor_leave_apply, name='doctor_leave_apply'),
    path('management/leaves/', views.admin_leave_management, name='admin_leaves'),

]