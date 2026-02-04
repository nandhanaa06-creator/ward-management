from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from .models import Patient, Ward, Bed, Booking, Doctor

# ==========================================
# 1. USER AUTHENTICATION FORMS
# ==========================================

class EmailSignupForm(UserCreationForm):
    email = forms.EmailField(required=True) 

    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields:
            self.fields[field].widget.attrs.update({'class': 'form-control'})

class EmailLoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].label = "Email Address"
        for field in self.fields:
            self.fields[field].widget.attrs.update({'class': 'form-control'})

class UserUpdateForm(forms.ModelForm):
    email = forms.EmailField(required=True, widget=forms.EmailInput(attrs={'class': 'form-control'}))

    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
        }

# ==========================================
# 2. CORE HOSPITAL FORMS (Patient, Bed, Booking)
# ==========================================

class PatientForm(forms.ModelForm):
    # --- Payment Fields (Not saved to Patient model, used for logic) ---
    card_number = forms.CharField(
        required=False,
        max_length=16, 
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '0000 0000 0000 0000'})
    )
    cvv = forms.CharField(
        required=False,
        max_length=3, 
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '123'})
    )
    expiry_date = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'MM/YY'})
    )
    upi_id = forms.CharField(
        required=False, 
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'username@oksbi'})
    )

    class Meta:
        model = Patient
        fields = ['name', 'age', 'gender', 'contact_number'] 
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Full Name'}),
            'age': forms.NumberInput(attrs={'class': 'form-control'}),
            'gender': forms.Select(choices=[('M', 'Male'), ('F', 'Female'), ('O', 'Other')], attrs={'class': 'form-control'}),
            'contact_number': forms.TextInput(attrs={'class': 'form-control'}),
        }

class BookingForm(forms.ModelForm):
    class Meta:
        model = Booking
        fields = ['medical_notes', 'doctor']
        widgets = {
            'medical_notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'doctor': forms.Select(attrs={'class': 'form-select'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only show active doctors in the dropdown
        self.fields['doctor'].queryset = Doctor.objects.filter(is_active=True)
        self.fields['doctor'].empty_label = "Select Consulting Doctor"

class TransferForm(forms.Form):
    new_bed = forms.ModelChoiceField(
        queryset=Bed.objects.filter(status='Available'),
        empty_label="Select a New Bed",
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    transfer_reason = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Why is the patient moving? (e.g. Requires ICU)'}),
        required=False
    )

# ==========================================
# 3. ADMIN & MANAGEMENT FORMS (Doctor, Ward, Bed)
class DoctorForm(forms.ModelForm):
    class Meta:
        model = Doctor
        # Add 'is_active' to this list 👇
        fields = ['name', 'specialization', 'phone', 'is_active','profile_pic'] 
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Display Name'}),
            'specialization': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Specialization'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Phone'}),
            # 'is_active' uses the default checkbox, which we style in HTML
        }

class WardForm(forms.ModelForm):
    class Meta:
        model = Ward
        fields = ['name', 'ward_type', 'floor']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., ICU North'}),
            'ward_type': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., General, ICU, Pediatric'}),
            'floor': forms.NumberInput(attrs={'class': 'form-control'}),
        }

class BedForm(forms.ModelForm):
    class Meta:
        model = Bed
        fields = ['bed_number', 'price_per_day']
        widgets = {
            'bed_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., A-101'}),
            'price_per_day': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '0.00'}),
        }

class BulkBedForm(forms.Form):
    start_number = forms.IntegerField(
        initial=1,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 1'})
    )
    count = forms.IntegerField(
        initial=10,
        min_value=1,
        max_value=100,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'How many beds?'})
    )
    price_per_day = forms.DecimalField(
        max_digits=10, 
        decimal_places=2,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '0.00'})
    )

# Add this inside ward/forms.py

class StaffUserForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Password'}))
    
    class Meta:
        model = User
        fields = ['username', 'email', 'password']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Username (for login)'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Email Address'}),
        }

    # ward/forms.py
from .models import LeaveReport

class LeaveRequestForm(forms.ModelForm):
    class Meta:
        model = LeaveReport
        fields = ['start_date', 'end_date', 'reason']
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'end_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'reason': forms.Textarea(attrs={'rows': 3, 'class': 'form-control', 'placeholder': 'Reason for leave...'}),
        }