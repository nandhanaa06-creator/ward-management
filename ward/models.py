from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User

# --- 1. WARD MODEL ---
# Inside ward/models.py
import re # <--- ADD THIS AT THE VERY TOP OF THE FILE

class Ward(models.Model):
    name = models.CharField(max_length=100)
    ward_type = models.CharField(max_length=50)
    floor = models.IntegerField()

    def __str__(self):
        return f"{self.name} - {self.ward_type}"

    # --- ADD THIS NEW FUNCTION ---
    @property
    def sorted_beds(self):
        """
        Returns beds sorted numerically (e.g., E1, E2, E10 instead of E1, E10, E2)
        """
        beds = list(self.beds.all())
        
        # This logic finds the numbers inside "E-10" or "A 5" and sorts by the number
        def sort_key(bed):
            numbers = re.findall(r'\d+', bed.bed_number) # Find all digits
            if numbers:
                return int(numbers[0]) # Return the first number found (e.g., 10)
            return 0 # If no number, put it first
            
        beds.sort(key=sort_key)
        return beds

# --- 2. BED MODEL ---
class Bed(models.Model):
    STATUS_CHOICES = [
        ('Available', 'Available'),
        ('Occupied', 'Occupied'),
        ('Maintenance', 'Maintenance'),
    ]
    
    ward = models.ForeignKey(Ward, on_delete=models.CASCADE, related_name='beds')
    bed_number = models.CharField(max_length=10)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Available')
    price_per_day = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.ward.name} - Bed {self.bed_number}"

# --- 3. PATIENT MODEL ---
class Patient(models.Model):
    name = models.CharField(max_length=200)
    age = models.IntegerField()
    gender = models.CharField(max_length=10)
    contact_number = models.CharField(max_length=15)
    # Optional payment info fields
    card_number = models.CharField(max_length=16, blank=True, null=True) 
    admission_date = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return self.name
    
from django.db import models
from django.contrib.auth.models import User  # <--- Ensure this import exists

class Doctor(models.Model):
    # --- NEW: Link to the Login System ---
    user = models.OneToOneField(User, on_delete=models.SET_NULL, null=True, blank=True)
    # -------------------------------------

    name = models.CharField(max_length=100, help_text="e.g. Dr. Sarah Smith")
    specialization = models.CharField(max_length=100, help_text="e.g. Cardiologist")
    phone = models.CharField(max_length=15)
    is_active = models.BooleanField(default=True)
    profile_pic = models.ImageField(upload_to='doctor_pics/', blank=True, null=True)

    def __str__(self):
        return f"{self.name} ({self.specialization})"
    
# --- 4. BOOKING MODEL (Replaces Admission) ---
class Booking(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE)
    bed = models.ForeignKey(Bed, on_delete=models.CASCADE, related_name='bookings')
    doctor = models.ForeignKey(Doctor, on_delete=models.SET_NULL, null=True, blank=True)
    
    admission_date = models.DateTimeField(auto_now_add=True)
    discharge_date = models.DateTimeField(null=True, blank=True)
    
    medical_notes = models.TextField(blank=True, null=True)
    total_bill = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    is_paid = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.patient.name} - Bed {self.bed.bed_number}"

    @property
    def is_active(self):
        return self.discharge_date is None

    # Auto-update Bed Status
    def save(self, *args, **kwargs):
        if self.is_active:
            self.bed.status = 'Occupied'
        else:
            self.bed.status = 'Available'
        self.bed.save()
        super().save(*args, **kwargs)

# ward/models.py

class LeaveReport(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
    ]

    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE)
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.doctor.name} - {self.status}"
