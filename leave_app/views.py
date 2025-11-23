from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from .models import LeaveApplication, LeaveBalance, UserProfile, Department
from django.contrib import messages
from django.utils import timezone
from datetime import date

@login_required
def dashboard(request):
    # Get or create user profile
    user_profile, created = UserProfile.objects.get_or_create(
        user=request.user,
        defaults={
            'user_type': 'teaching',
        }
    )
    
    if request.method == 'POST':
        leave_type = request.POST['leave_type']
        start_date = request.POST['start_date']
        end_date = request.POST['end_date']
        reason = request.POST['reason']
        session = request.POST.get('session', 'full_day')
        end_session = request.POST.get('end_session', 'full_day')
        document = request.FILES.get('document')
        
        # Determine initial status based on user type
        if user_profile.user_type == 'teaching':
            initial_status = 'pending_hod'
        else:
            initial_status = 'pending_superintendent'
        
        # Create leave application
        application = LeaveApplication.objects.create(
            teacher=request.user,
            leave_type=leave_type,
            start_date=start_date,
            end_date=end_date,
            session=session,
            end_session=end_session,
            reason=reason,
            status=initial_status
        )
        
        # Handle document upload
        if document:
            application.document = document
            application.document_name = document.name
            application.save()
        
        messages.success(request, 'Leave application submitted successfully!')
        return redirect('dashboard')
    
    # Get user's leave applications
    applications = LeaveApplication.objects.filter(teacher=request.user).order_by('-applied_date')
    
    # Get or create leave balance (for both teaching and non-teaching staff)
    leave_balance = None
    if user_profile.user_type in ['teaching', 'non_teaching']:
        leave_balance, created = LeaveBalance.objects.get_or_create(
            user=request.user, 
            year=date.today().year,
            defaults={'total_leaves': 15.0, 'leaves_taken': 0.0}
        )
    
    # Calculate pending leaves
    pending_leaves = applications.filter(status__in=['pending_hod', 'pending_superintendent', 'pending_principal'])
    
    context = {
        'applications': applications,
        'leave_balance': leave_balance,
        'pending_leaves': pending_leaves,
        'user_profile': user_profile,
        'date': date.today(),
    }
    
    # Add specific data based on user role
    if user_profile.is_hod and user_profile.department:
        context['pending_approvals'] = LeaveApplication.objects.filter(
            teacher__userprofile__department=user_profile.department,
            teacher__userprofile__user_type='teaching',
            status='pending_hod'
        ).order_by('-applied_date')
        context['pending_count'] = context['pending_approvals'].count()
        context['hod_pending_count'] = context['pending_count']
    
    elif user_profile.is_superintendent:
        context['pending_approvals'] = LeaveApplication.objects.filter(
            teacher__userprofile__user_type='non_teaching',
            status='pending_superintendent'
        ).order_by('-applied_date')
        context['pending_count'] = context['pending_approvals'].count()
        context['superintendent_pending_count'] = context['pending_count']
    
    elif user_profile.is_principal:
        teaching_pending = LeaveApplication.objects.filter(
            status='pending_principal',
            teacher__userprofile__user_type='teaching'
        )
        non_teaching_pending = LeaveApplication.objects.filter(
            status='pending_principal', 
            teacher__userprofile__user_type='non_teaching'
        )
        context['principal_pending'] = list(teaching_pending) + list(non_teaching_pending)
        context['total_pending'] = teaching_pending.count() + non_teaching_pending.count()
        context['principal_pending_count'] = context['total_pending']
    
    elif user_profile.is_teaching_admin:
        context['teaching_staff_applications'] = LeaveApplication.objects.filter(
            teacher__userprofile__user_type='teaching'
        ).order_by('-applied_date')
        context['teaching_pending_count'] = LeaveApplication.objects.filter(
            teacher__userprofile__user_type='teaching',
            status__in=['pending_hod', 'pending_principal']
        ).count()
    
    elif user_profile.is_non_teaching_admin:
        context['non_teaching_staff_applications'] = LeaveApplication.objects.filter(
            teacher__userprofile__user_type='non_teaching'
        ).order_by('-applied_date')
        context['non_teaching_pending_count'] = LeaveApplication.objects.filter(
            teacher__userprofile__user_type='non_teaching',
            status__in=['pending_superintendent', 'pending_principal']
        ).count()
    
    return render(request, 'dashboard.html', context)

@login_required
def approve_leave(request, application_id, action):
    application = get_object_or_404(LeaveApplication, id=application_id)
    user_profile = UserProfile.objects.get(user=request.user)
    
    # TEACHING STAFF WORKFLOW
    if application.teacher.userprofile.user_type == 'teaching':
        if user_profile.is_hod and application.status == 'pending_hod':
            if action == 'approve':
                application.status = 'pending_principal'
                application.hod_approval_date = timezone.now()
                application.save()
                messages.success(request, 'Leave application forwarded to Principal!')
            elif action == 'reject':
                application.status = 'rejected'
                application.hod_approval_date = timezone.now()
                application.rejected_by = request.user
                application.rejected_date = timezone.now()
                application.save()
                messages.success(request, 'Leave application rejected!')
        
        elif user_profile.is_principal and application.status == 'pending_principal':
            if action == 'approve':
                application.status = 'approved'
                application.principal_approval_date = timezone.now()
                
                # Update leave balance
                leave_days = application.calculate_leave_days()
                leave_balance, created = LeaveBalance.objects.get_or_create(
                    user=application.teacher,
                    year=date.today().year,
                    defaults={'total_leaves': 15.0, 'leaves_taken': 0.0}
                )
                from decimal import Decimal
                leave_balance.leaves_taken += Decimal(str(leave_days))
                leave_balance.save()
                
                application.save()
                messages.success(request, 'Leave application approved!')
            elif action == 'reject':
                application.status = 'rejected'
                application.principal_approval_date = timezone.now()
                application.rejected_by = request.user
                application.rejected_date = timezone.now()
                application.save()
                messages.success(request, 'Leave application rejected!')
    
    # NON-TEACHING STAFF WORKFLOW
    else:
        if user_profile.is_superintendent and application.status == 'pending_superintendent':
            if action == 'approve':
                application.status = 'pending_principal'
                application.superintendent_approval_date = timezone.now()
                application.save()
                messages.success(request, 'Leave application forwarded to Principal!')
            elif action == 'reject':
                application.status = 'rejected'
                application.superintendent_approval_date = timezone.now()
                application.rejected_by = request.user
                application.rejected_date = timezone.now()
                application.save()
                messages.success(request, 'Leave application rejected!')
        
        elif user_profile.is_principal and application.status == 'pending_principal':
            if action == 'approve':
                application.status = 'approved'
                application.principal_approval_date = timezone.now()
                
                # Update leave balance for non-teaching staff too
                leave_days = application.calculate_leave_days()
                leave_balance, created = LeaveBalance.objects.get_or_create(
                    user=application.teacher,
                    year=date.today().year,
                    defaults={'total_leaves': 15.0, 'leaves_taken': 0.0}
                )
                from decimal import Decimal
                leave_balance.leaves_taken += Decimal(str(leave_days))
                leave_balance.save()
                
                application.save()
                messages.success(request, 'Leave application approved!')
            elif action == 'reject':
                application.status = 'rejected'
                application.principal_approval_date = timezone.now()
                application.rejected_by = request.user
                application.rejected_date = timezone.now()
                application.save()
                messages.success(request, 'Leave application rejected!')
    
    return redirect('dashboard')