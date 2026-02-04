from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.decorators import login_required, user_passes_test
from .models import Ward, Bed, Patient, Booking
from .forms import PatientForm, WardForm, BedForm, EmailSignupForm,BookingForm,TransferForm

# --- AUTHENTICATION VIEWS ---

def signup(request):
    if request.method == 'POST':
        form = EmailSignupForm(request.POST) # Use our new form
        if form.is_valid():
            form.save()
            return redirect('login')
    else:
        form = EmailSignupForm()
    return render(request, 'signup.html', {'form': form})
# --- PUBLIC VIEWS ---

# In views.py
from django.db.models import Q 

def home(request):
    wards = Ward.objects.all()
    
    # 1. Fetch exact Ward Types from DB to prevent mismatches
    existing_types = Ward.objects.values_list('ward_type', flat=True).distinct()

    query = request.GET.get('q')
    ward_type = request.GET.get('type')
    
    # DEBUG PRINT: Check your terminal to see this!
    print(f"DEBUG: Search='{query}', Type='{ward_type}'")

    if query:
        # 2. Filter by Name OR Bed Number
        # Note: We use 'beds__bed_number' because related_name='beds'
        wards = wards.filter(
            Q(name__icontains=query) | 
            Q(beds__bed_number__icontains=query) 
        ).distinct()

    if ward_type and ward_type != 'All':
        wards = wards.filter(ward_type=ward_type)

    print(f"DEBUG: Found {wards.count()} wards")

    context = {
        'wards': wards,
        'search_query': query, 
        'selected_type': ward_type,
        'ward_types': existing_types
    }
    return render(request, 'home.html', context)


def ward_detail(request, ward_id):
    """
    Shows details of a specific ward.
    Requires login to view details/book.
    """
    ward = get_object_or_404(Ward, id=ward_id)
    
    # CORRECT: Access it like a variable, and do not use .order_by()
    # (The sorting is already done inside your models.py)
    beds = ward.sorted_beds
    
    return render(request, 'ward_detail.html', {'ward': ward, 'beds': beds})
# --- ADMIN VIEWS ---

@user_passes_test(lambda u: u.is_superuser)
def admin_dashboard(request):
    """
    Special dashboard only for Admins.
    """
    wards = Ward.objects.all()
    
    # Calculate stats
    total_beds = Bed.objects.count()
    occupied_beds = Bed.objects.filter(status='Occupied').count()
    available_beds = Bed.objects.filter(status='Available').count()
    
    context = {
        'wards': wards,
        'total_beds': total_beds,
        'occupied': occupied_beds,
        'available': available_beds
    }
    return render(request, 'admin_dashboard.html', context)

@user_passes_test(lambda u: u.is_superuser)
def add_ward(request):
    if request.method == 'POST':
        form = WardForm(request.POST)
        if form.is_valid():
            form.save()
            # Redirect to the Admin Dashboard after adding
            return redirect('admin_dashboard') 
    else:
        form = WardForm()
    return render(request, 'add_ward.html', {'form': form})

@user_passes_test(lambda u: u.is_superuser)
def add_bed(request, ward_id):
    ward = get_object_or_404(Ward, id=ward_id)
    if request.method == 'POST':
        form = BedForm(request.POST)
        if form.is_valid():
            bed = form.save(commit=False)
            bed.ward = ward
            bed.save()
            return redirect('ward_detail', ward_id=ward.id)
    else:
        form = BedForm()
    return render(request, 'add_bed.html', {'form': form, 'ward': ward})

# --- ACTION VIEWS (Admit/Discharge) ---

# In views.py, update admit_patient

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from .models import Bed, Booking, LeaveReport, Doctor
from .forms import PatientForm, BookingForm

@login_required
def admit_patient(request, bed_id):
    bed = get_object_or_404(Bed, id=bed_id)
    
    # Check if bed is already taken
    if bed.status == 'Occupied':
        return redirect('ward_detail', ward_id=bed.ward.id)

    if request.method == 'POST':
        patient_form = PatientForm(request.POST)
        booking_form = BookingForm(request.POST)
        
        if patient_form.is_valid() and booking_form.is_valid():
            # 1. Save Patient
            patient = patient_form.save()
            
            # 2. Save Booking
            booking = booking_form.save(commit=False)
            booking.patient = patient
            booking.bed = bed
            booking.user = request.user
            
            # The 'doctor' field is already filled by booking_form from the dropdown
            
            booking.save()
            
            # 3. Update Bed Status
            bed.status = 'Occupied'
            bed.save()
            
            return redirect('ward_detail', ward_id=bed.ward.id)
            
    else:
        # GET Request: Initialize empty forms
        patient_form = PatientForm()
        booking_form = BookingForm()

    # =========================================================
    # 🛑 FILTER DOCTORS ON LEAVE
    # This logic runs for both GET (display) and POST (safety)
    # =========================================================
    today = timezone.now().date()

    # 1. Find doctors who have an 'Approved' leave overlapping with TODAY
    doctors_on_leave = LeaveReport.objects.filter(
        status='Approved',
        start_date__lte=today,  # Leave started before or on today
        end_date__gte=today     # Leave ends after or on today
    ).values_list('doctor_id', flat=True)

    # 2. Update the dropdown list to EXCLUDE these doctors
    if 'doctor' in booking_form.fields:
        booking_form.fields['doctor'].queryset = Doctor.objects.exclude(id__in=doctors_on_leave)
    # =========================================================

    return render(request, 'admit_patient.html', {
        'form': patient_form,         # Standard form variable
        'patient_form': patient_form, # Explicit variable
        'booking_form': booking_form, # Contains the filtered Doctor dropdown
        'bed': bed
    })
# In views.py

@login_required
def profile(request):
    # Update to query Booking model
    my_bookings = Booking.objects.filter(user=request.user).order_by('-admission_date')
    return render(request, 'profile.html', {'bookings': my_bookings})

from django.utils import timezone
from datetime import timedelta

# ... inside views.py ...

@login_required
def discharge_patient(request, bed_id):
    bed = get_object_or_404(Bed, id=bed_id)
    
    # Find active booking
    booking = Booking.objects.filter(bed=bed, discharge_date__isnull=True).first()
    
    if booking:
        # NORMAL DISCHARGE
        booking.discharge_date = timezone.now()
        
        # Calculate Bill
        days = (booking.discharge_date.date() - booking.admission_date.date()).days
        if days == 0: days = 1
        booking.total_bill = days * bed.price_per_day
        booking.is_paid = True
        booking.save() # This triggers Bed status -> Available
        
        return redirect('bill_receipt', booking_id=booking.id)
    
    else:
        # GHOST DATA FIX (Force Reset)
        # If bed is occupied but no booking exists, just reset the bed.
        bed.status = 'Available'
        bed.save()
        return redirect('ward_detail', ward_id=bed.ward.id)
    
@user_passes_test(lambda u: u.is_superuser)
def edit_ward(request, ward_id):
    ward = get_object_or_404(Ward, id=ward_id)
    
    if request.method == 'POST':
        # "instance=ward" tells Django to update this specific ward, not create a new one
        form = WardForm(request.POST, instance=ward)
        if form.is_valid():
            form.save()
            return redirect('admin_dashboard')
    else:
        # Pre-fill the form with current data
        form = WardForm(instance=ward)
    
    # We can reuse the add_ward.html template or create a new one. 
    # Let's create a new one for clarity.
    return render(request, 'edit_ward.html', {'form': form, 'ward': ward})

# In views.py

@user_passes_test(lambda u: u.is_superuser)
def edit_bed(request, bed_id):
    bed = get_object_or_404(Bed, id=bed_id)
    
    if request.method == 'POST':
        # "instance=bed" pre-fills the form with existing data
        form = BedForm(request.POST, instance=bed)
        if form.is_valid():
            form.save()
            # Redirect back to the ward detail page containing this bed
            return redirect('ward_detail', ward_id=bed.ward.id)
    else:
        form = BedForm(instance=bed)
    
    return render(request, 'edit_bed.html', {'form': form, 'bed': bed})

# In views.py

@login_required
def bill_receipt(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    
    days_stayed = (booking.discharge_date.date() - booking.admission_date.date()).days
    if days_stayed == 0: days_stayed = 1
        
    context = {
        'booking': booking, # Pass 'booking' instead of 'admission'
        'days_stayed': days_stayed,
        'generated_date': timezone.now()
    }
    return render(request, 'bill_receipt.html', context)

# In views.py
from .forms import UserUpdateForm # Make sure to import it at the top

@login_required
def edit_profile(request):
    if request.method == 'POST':
        form = UserUpdateForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            # Redirect back to the profile page after saving
            return redirect('profile')
    else:
        # Pre-fill the form with the current user's data
        form = UserUpdateForm(instance=request.user)

    return render(request, 'edit_profile.html', {'form': form})

from django.shortcuts import render, get_object_or_404
from .models import Bed, Booking

def bed_detail(request, bed_id):
    bed = get_object_or_404(Bed, id=bed_id)
    # Look for BOOKING, not Admission
    current_booking = Booking.objects.filter(bed=bed, discharge_date__isnull=True).first()
    
    context = {
        'bed': bed,
        'booking': current_booking
    }
    return render(request, 'bed_detail.html', context)

# Inside views.py
from .forms import BulkBedForm # Make sure to import it!

# In views.py

@user_passes_test(lambda u: u.is_superuser)
def bulk_add_beds(request, ward_id):
    ward = get_object_or_404(Ward, id=ward_id)
    
    if request.method == 'POST':
        form = BulkBedForm(request.POST)
        if form.is_valid():
            start = form.cleaned_data['start_number']
            count = form.cleaned_data['count']
            price = form.cleaned_data['price_per_day']
            
            # 1. Clean the name (e.g., "Ward D" -> "D")
            clean_name = ward.name.lower().replace('ward', '').strip().upper()
            
            # 2. prefix is just the letter now (NO HYPHEN)
            prefix = f"{clean_name}"
            
            for i in range(count):
                # Generate: D1, D2, D3...
                bed_num = f"{prefix}{start + i}"
                
                if not Bed.objects.filter(ward=ward, bed_number=bed_num).exists():
                    Bed.objects.create(
                        ward=ward,
                        bed_number=bed_num,
                        price_per_day=price,
                        status='Available'
                    )
            
            return redirect('ward_detail', ward_id=ward.id)
    else:
        form = BulkBedForm()

    return render(request, 'bulk_add_beds.html', {'form': form, 'ward': ward})
# In views.py

@user_passes_test(lambda u: u.is_superuser)
def delete_all_beds(request, ward_id):
    ward = get_object_or_404(Ward, id=ward_id)
    
    if request.method == 'POST':
        # Delete all beds in this ward
        ward.beds.all().delete()
        return redirect('ward_detail', ward_id=ward.id)
    
    return render(request, 'confirm_delete_beds.html', {'ward': ward})

from .utils import render_to_pdf
from django.http import HttpResponse

@login_required
def download_invoice_pdf(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    
    # Re-calculate days for the PDF (same logic as before)
    days_stayed = (booking.discharge_date.date() - booking.admission_date.date()).days
    if days_stayed == 0: days_stayed = 1
    
    data = {
        'booking': booking,
        'days_stayed': days_stayed,
        'generated_date': timezone.now()
    }
    
    pdf = render_to_pdf('invoice_pdf.html', data)
    
    # If PDF generation works, return it. Otherwise return error.
    if pdf:
        response = HttpResponse(pdf, content_type='application/pdf')
        filename = f"Invoice_{booking.id}.pdf"
        # 'attachment' forces download. Change to 'inline' to view in browser first.
        content = f"attachment; filename={filename}"
        response['Content-Disposition'] = content
        return response
    
    return HttpResponse("Error Rendering PDF", status=400)

# In ward/views.py

@login_required
def bulk_reserve(request):
    if request.method == 'POST':
        bed_ids = request.POST.getlist('selected_beds')
        
        # Create a "Placeholder" patient for reservation
        # We use a loop to create a unique placeholder for each bed
        for bed_id in bed_ids:
            bed = get_object_or_404(Bed, id=bed_id)
            
            if bed.status == 'Available':
                # 1. Create Placeholder Patient
                placeholder_patient = Patient.objects.create(
                    name="Reserved (Pending Details)",
                    age=0,
                    gender="Other",
                    contact_number=request.user.email or "0000000000"
                )
                
                # 2. Create Booking linked to this User
                Booking.objects.create(
                    user=request.user,
                    patient=placeholder_patient,
                    bed=bed,
                    medical_notes="Bulk Reservation - Waiting for details"
                )
                # (The Booking.save() method automatically sets bed.status = 'Occupied')

        return redirect('profile') # Send them to profile to finish the job
    
    return redirect('home')

# In ward/views.py

@login_required
def complete_booking(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id, user=request.user)
    patient = booking.patient
    
    if request.method == 'POST':
        form = PatientForm(request.POST, instance=patient) # Update existing patient
        if form.is_valid():
            form.save()
            # Update the name so it's no longer "Reserved"
            return redirect('profile')
    else:
        # Pre-fill form (but clear the "Reserved" name so they can type)
        patient.name = "" 
        patient.age = None
        form = PatientForm(instance=patient)

    return render(request, 'admit_patient.html', {
        'form': form, 
        'bed': booking.bed,
        'patient_form': form,
        'booking_form': BookingForm(instance=booking) # Allow editing notes too
    })


from django.utils import timezone

@login_required
def transfer_patient(request, booking_id):
    # 1. Get the CURRENT active booking
    old_booking = get_object_or_404(Booking, id=booking_id)
    
    if request.method == 'POST':
        form = TransferForm(request.POST)
        if form.is_valid():
            new_bed = form.cleaned_data['new_bed']
            reason = form.cleaned_data['transfer_reason']
            
            # --- A. CLOSE THE OLD BOOKING ---
            old_booking.discharge_date = timezone.now()
            old_booking.save()
            
            # Free up the old bed
            old_bed = old_booking.bed
            old_bed.status = 'Available' # Or 'Cleaning' if you added that feature
            old_bed.save()
            
            # --- B. CREATE THE NEW BOOKING ---
            Booking.objects.create(
                user=request.user,
                patient=old_booking.patient, # Same patient
                bed=new_bed,
                admission_date=timezone.now(), # Start clock NOW
                medical_notes=f"Transferred from {old_bed.ward.name} ({old_bed.bed_number}). Reason: {reason}"
            )
            
            # Occupy the new bed
            new_bed.status = 'Occupied'
            new_bed.save()
            
            return redirect('profile')
            
    else:
        # Only show available beds in the dropdown
        form = TransferForm()
        form.fields['new_bed'].queryset = Bed.objects.filter(status='Available').order_by('ward__name', 'bed_number')

    return render(request, 'transfer_patient.html', {
        'form': form, 
        'booking': old_booking,
        'patient': old_booking.patient
    })

# In ward/views.py
from .forms import DoctorForm # Import the new form

# In ward/views.py
from .forms import DoctorForm, StaffUserForm # Make sure to import StaffUserForm

@user_passes_test(lambda u: u.is_superuser)
def add_doctor(request):
    if request.method == 'POST':
        user_form = StaffUserForm(request.POST)
        profile_form = DoctorForm(request.POST)
        
        if user_form.is_valid() and profile_form.is_valid():
            # 1. Create the User Account (Login Info)
            user = user_form.save(commit=False)
            user.set_password(user_form.cleaned_data['password']) # Encrypt the password
            user.save()
            
            # 2. Create the Doctor Profile (Linked to that User)
            doctor = profile_form.save(commit=False)
            doctor.user = user  # <--- LINK THEM HERE
            doctor.save()
            
            return redirect('admin_dashboard')
            
    else:
        user_form = StaffUserForm()
        profile_form = DoctorForm()
    
    return render(request, 'add_doctor.html', {
        'user_form': user_form,
        'profile_form': profile_form
    })
# ward/views.py




# ward/views.py
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from .models import Doctor, Booking  # <--- Make sure both models are imported

@login_required
def doctor_dashboard(request):
    # 1. SECURITY CHECK: Is the logged-in user actually a doctor?
    try:
        # Access the linked Doctor profile
        doctor_profile = request.user.doctor 
    except Doctor.DoesNotExist:
        # If they are NOT a doctor, redirect them
        return redirect('home')

    # 2. GET MY PATIENTS
    # We find patients assigned to THIS doctor who have NOT been discharged yet.
    my_patients = Booking.objects.filter(
        doctor=doctor_profile,
        discharge_date__isnull=True  # <--- This fixes the "Field Error"
    ).order_by('-admission_date')

    # 3. Send to template
    context = {
        'doctor': doctor_profile,
        'patients': my_patients
    }
    return render(request, 'doctor_dashboard.html', context)


from django.contrib.auth import login, authenticate
from django.contrib.auth.forms import AuthenticationForm

def custom_login(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            
            # --- THE TRAFFIC COP LOGIC ---
            
            # 1. If it's the Superuser (Admin) -> Go to Admin Dashboard
            if user.is_superuser:
                return redirect('admin_dashboard')
            
            # 2. If it's a Doctor -> Go to Doctor Dashboard
            elif hasattr(user, 'doctor'): 
                return redirect('doctor_dashboard')
            
            # 3. Everyone else (Patients) -> Go to Home
            else:
                return redirect('home')
                
    else:
        form = AuthenticationForm()
    
    return render(request, 'registration/login.html', {'form': form})

# ward/views.py
from django.shortcuts import render, redirect, get_object_or_404
from .models import Doctor
from .forms import DoctorForm, StaffUserForm

# 1. MAIN DASHBOARD (List + Add Modal)
@user_passes_test(lambda u: u.is_superuser)
def manage_doctors(request):
    doctors = Doctor.objects.all()
    
    # Handle "Add Doctor" Form Submission inside the modal
    if request.method == 'POST':
        user_form = StaffUserForm(request.POST)
        # 1. ADD 'request.FILES' HERE 👇
        profile_form = DoctorForm(request.POST, request.FILES) 
        
        if user_form.is_valid() and profile_form.is_valid():
            user = user_form.save(commit=False)
            user.set_password(user_form.cleaned_data['password'])
            user.save()
            
            doctor = profile_form.save(commit=False)
            doctor.user = user
            doctor.save()
            return redirect('manage_doctors')
    else:
        user_form = StaffUserForm()
        profile_form = DoctorForm()
    
    return render(request, 'manage_doctors.html', {
        'doctors': doctors,
        'user_form': user_form,
        'profile_form': profile_form
    })

# 2. EDIT DOCTOR (Separate Page)
@user_passes_test(lambda u: u.is_superuser)
def edit_doctor(request, doctor_id):
    doctor = get_object_or_404(Doctor, id=doctor_id)
    # We edit the Profile, but we don't usually let admin change password here easily
    if request.method == 'POST':
        form = DoctorForm(request.POST, instance=doctor)
        if form.is_valid():
            form.save()
            return redirect('manage_doctors')
    else:
        form = DoctorForm(instance=doctor)
    
    return render(request, 'edit_doctor.html', {'form': form, 'doctor': doctor})

# 3. DELETE DOCTOR
@user_passes_test(lambda u: u.is_superuser)
def delete_doctor(request, doctor_id):
    doctor = get_object_or_404(Doctor, id=doctor_id)
    if doctor.user:
        doctor.user.delete() # Delete the Login Account (cascades to Doctor profile)
    else:
        doctor.delete()
    return redirect('manage_doctors')

# ward/views.py

@login_required
def patient_chart(request, booking_id):
    # 1. Get the booking
    booking = get_object_or_404(Booking, id=booking_id)
    
    # Security: Only let the assigned doctor (or superuser) see this
    if not request.user.is_superuser:
        if hasattr(request.user, 'doctor') and booking.doctor != request.user.doctor:
            return redirect('doctor_dashboard') # Stop prying eyes!

    # 2. Handle Form Submission
    if request.method == 'POST':
        
        # --- DISCHARGE LOGIC ---
        if 'discharge_patient' in request.POST:
            # Set the time they left. This automatically makes them "inactive" in your system.
            booking.discharge_date = timezone.now()
            booking.save()
            
            # Free up the bed
            bed = booking.bed
            bed.status = 'Available'
            bed.save()
            
            return redirect('doctor_dashboard')

        # --- UPDATE NOTES LOGIC ---
        else:
            new_notes = request.POST.get('medical_notes')
            booking.medical_notes = new_notes
            booking.save()
            # Stay on the same page so they can keep typing
            return redirect('patient_chart', booking_id=booking.id)

    return render(request, 'patient_chart.html', {'booking': booking})

# ward/views.py
from .models import LeaveReport
from .forms import LeaveRequestForm

@login_required
def doctor_leave_apply(request):
    # Security: Ensure only doctors can access
    if not hasattr(request.user, 'doctor'):
        return redirect('home')
        
    doctor = request.user.doctor
    my_leaves = LeaveReport.objects.filter(doctor=doctor).order_by('-created_at')

    if request.method == 'POST':
        form = LeaveRequestForm(request.POST)
        if form.is_valid():
            leave = form.save(commit=False)
            leave.doctor = doctor
            leave.save()
            return redirect('doctor_leave_apply')
    else:
        form = LeaveRequestForm()

    return render(request, 'doctor_leave.html', {
        'form': form, 
        'my_leaves': my_leaves
    })

# ward/views.py

@user_passes_test(lambda u: u.is_superuser)
def admin_leave_management(request):
    # Get all pending leaves
    pending_leaves = LeaveReport.objects.filter(status='Pending').order_by('start_date')
    
    # Handle the Action (Approve/Reject)
    if request.method == 'POST':
        leave_id = request.POST.get('leave_id')
        action = request.POST.get('action') # 'approve' or 'reject'
        
        leave = get_object_or_404(LeaveReport, id=leave_id)
        if action == 'approve':
            leave.status = 'Approved'
        elif action == 'reject':
            leave.status = 'Rejected'
        leave.save()
        return redirect('admin_leaves')

    return render(request, 'admin_leaves.html', {'pending_leaves': pending_leaves})

# ward/views.py

# Add this at the bottom
def about_us(request):
    return render(request, 'about_us.html')

def contact_us(request):
    return render(request, 'contact_us.html')

def our_departments(request):
    return render(request, 'our_departments.html')

def our_doctors(request):
    # Fetch all active doctors to show on the page
    doctors = Doctor.objects.filter(is_active=True)
    return render(request, 'our_doctors.html', {'doctors': doctors})