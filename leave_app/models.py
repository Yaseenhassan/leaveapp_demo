from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator
from datetime import timedelta, date
import math

class Department(models.Model):
    name = models.CharField(max_length=100)
    
    def __str__(self):
        return self.name

class UserProfile(models.Model):
    USER_TYPES = [
        ('teaching', 'Teaching Staff'),
        ('non_teaching', 'Non-Teaching Staff'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, null=True, blank=True)
    user_type = models.CharField(max_length=20, choices=USER_TYPES, default='teaching')
    is_hod = models.BooleanField(default=False)
    is_principal = models.BooleanField(default=False)
    is_superintendent = models.BooleanField(default=False)
    is_teaching_admin = models.BooleanField(default=False)
    is_non_teaching_admin = models.BooleanField(default=False)
    
    def __str__(self):
        return f"{self.user.username} - {self.get_user_type_display()}"

class LeaveApplication(models.Model):
    LEAVE_TYPES = [
        ('sick', 'Sick Leave'),
        ('casual', 'Casual Leave'),
        ('vacation', 'Vacation Leave'),
        ('personal', 'Personal Leave'),
    ]
    
    STATUS_CHOICES = [
        ('pending_hod', 'Pending HOD Approval'),
        ('pending_superintendent', 'Pending Superintendent Approval'),
        ('pending_principal', 'Pending Principal Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]
    
    SESSION_CHOICES = [
        ('full_day', 'Full Day'),
        ('forenoon', 'Forenoon (AM)'),
        ('afternoon', 'Afternoon (PM)'),
    ]
    
    teacher = models.ForeignKey(User, on_delete=models.CASCADE)
    leave_type = models.CharField(max_length=20, choices=LEAVE_TYPES)
    start_date = models.DateField()
    end_date = models.DateField()
    session = models.CharField(max_length=20, choices=SESSION_CHOICES, default='full_day')
    end_session = models.CharField(max_length=20, choices=SESSION_CHOICES, default='full_day')
    reason = models.TextField()
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default='pending_hod')
    applied_date = models.DateTimeField(auto_now_add=True)
    hod_approval_date = models.DateTimeField(null=True, blank=True)
    superintendent_approval_date = models.DateTimeField(null=True, blank=True)
    principal_approval_date = models.DateTimeField(null=True, blank=True)
    
    # Rejection tracking
    rejected_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='rejected_applications')
    rejection_reason = models.TextField(blank=True)
    rejected_date = models.DateTimeField(null=True, blank=True)
    
    # Document attachment
    document = models.FileField(upload_to='leave_documents/%Y/%m/%d/', null=True, blank=True)
    document_name = models.CharField(max_length=255, blank=True)
    
    def calculate_leave_days(self):
        """
        Calculate leave days accurately with both start and end sessions
        Monday Afternoon to Tuesday Forenoon = 1.0 day
        """
        from decimal import Decimal
        
        # Single day leave
        if self.start_date == self.end_date:
            if self.start_date.weekday() >= 5:  # Weekend
                return Decimal('0.0')
            if self.session == 'full_day' or self.end_session == 'full_day':
                return Decimal('1.0')
            return Decimal('0.5')
        
        # Multi-day leave calculation
        total_days = Decimal('0.0')
        current_date = self.start_date
        
        while current_date <= self.end_date:
            # Skip weekends
            if current_date.weekday() < 5:
                # First day of leave
                if current_date == self.start_date:
                    if self.session == 'afternoon':
                        total_days += Decimal('0.5')
                    else:
                        total_days += Decimal('1.0')
                # Last day of leave
                elif current_date == self.end_date:
                    if self.end_session == 'forenoon':
                        total_days += Decimal('0.5')
                    else:
                        total_days += Decimal('1.0')
                # Intermediate days (full days)
                else:
                    total_days += Decimal('1.0')
            
            current_date += timedelta(days=1)
        
        return total_days
    
    def get_current_approver(self):
        """Return who currently needs to approve this application"""
        if self.status == 'pending_hod':
            return "HOD"
        elif self.status == 'pending_superintendent':
            return "Superintendent"
        elif self.status == 'pending_principal':
            return "Principal"
        elif self.status == 'approved':
            return "Completed - Approved"
        elif self.status == 'rejected':
            return "Completed - Rejected"
        else:
            return "Unknown"
    
    def __str__(self):
        return f"{self.teacher.username} - {self.leave_type} - {self.status}"

class LeaveBalance(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    year = models.IntegerField(default=date.today().year)
    total_leaves = models.DecimalField(max_digits=4, decimal_places=1, default=15.0)
    leaves_taken = models.DecimalField(max_digits=4, decimal_places=1, default=0.0)
    
    @property
    def available_leaves(self):
        return self.total_leaves - self.leaves_taken
    
    def __str__(self):
        return f"{self.user.username} - {self.year} - {self.available_leaves} days left"