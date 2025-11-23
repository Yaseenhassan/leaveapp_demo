from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.http import HttpResponseRedirect
from django.contrib import messages
from .models import Department, UserProfile, LeaveApplication, LeaveBalance
from django.contrib.auth.models import User
from datetime import date

# Custom Admin Site with College Branding
class CollegeAdminSite(admin.AdminSite):
    site_header = "🏫 College Leave Management System - Admin Panel"
    site_title = "College Leave System"
    index_title = "📊 College Administration Dashboard"
    site_url = "/"  # Link back to main site

    def get_urls(self):
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path('reset-balances/', self.admin_view(self.reset_balances_view), name='reset_balances'),
        ]
        return custom_urls + urls

    def reset_balances_view(self, request):
        if request.method == 'POST':
            current_year = date.today().year
            staff_users = User.objects.filter(
                userprofile__user_type__in=['teaching', 'non_teaching']
            )
            
            reset_count = 0
            for user in staff_users:
                LeaveBalance.objects.update_or_create(
                    user=user,
                    year=current_year,
                    defaults={'total_leaves': 15.0, 'leaves_taken': 0.0}
                )
                reset_count += 1
            
            messages.success(request, f'✅ Successfully reset leave balances for {reset_count} staff members for year {current_year}!')
            return HttpResponseRedirect('../')
        
        # Show confirmation page
        staff_count = User.objects.filter(
            userprofile__user_type__in=['teaching', 'non_teaching']
        ).count()
        current_year = date.today().year
        
        return self._render_confirmation_page(request, staff_count, current_year)
    
    def _render_confirmation_page(self, request, staff_count, current_year):
        from django.template.response import TemplateResponse
        context = {
            **self.each_context(request),
            'title': 'Reset Leave Balances',
            'staff_count': staff_count,
            'current_year': current_year,
        }
        return TemplateResponse(request, 'admin/reset_balances_confirmation.html', context)

# Create custom admin instance
college_admin_site = CollegeAdminSite(name='college_admin')

# Custom Department Admin
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ['name', 'staff_count']
    search_fields = ['name']
    
    def staff_count(self, obj):
        count = UserProfile.objects.filter(department=obj).count()
        return f"👥 {count} staff"
    staff_count.short_description = "Total Staff"

# Custom UserProfile Admin
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'email_display', 'department', 'user_type', 'role_display', 'leave_balance_link']
    list_filter = ['user_type', 'department', 'is_hod', 'is_principal', 'is_superintendent']
    search_fields = ['user__username', 'user__first_name', 'user__last_name', 'user__email']
    readonly_fields = ['user']
    
    def email_display(self, obj):
        return obj.user.email if obj.user.email else "No email"
    email_display.short_description = "📧 Email"
    
    def role_display(self, obj):
        roles = []
        if obj.is_hod:
            roles.append("🎓 HOD")
        if obj.is_principal:
            roles.append("👑 Principal")
        if obj.is_superintendent:
            roles.append("📋 Superintendent")
        if obj.is_teaching_admin:
            roles.append("👨‍🏫 Teaching Admin")
        if obj.is_non_teaching_admin:
            roles.append("👨‍💼 Non-Teaching Admin")
        return " | ".join(roles) if roles else "📝 Staff Member"
    role_display.short_description = "🎯 Roles"
    
    def leave_balance_link(self, obj):
        current_year = date.today().year
        balance = LeaveBalance.objects.filter(user=obj.user, year=current_year).first()
        if balance:
            url = reverse('college_admin:leave_app_leavebalance_changelist') + f'?user__id__exact={obj.user.id}'
            return format_html('<a href="{}">{} days left</a>', url, balance.available_leaves)
        return "15 days (default)"
    leave_balance_link.short_description = "📅 Leave Balance"

# Custom LeaveApplication Admin
class LeaveApplicationAdmin(admin.ModelAdmin):
    list_display = ['teacher_name', 'leave_type_display', 'date_range', 'session_info', 'status_display', 'days_calculated', 'applied_date']
    list_filter = ['status', 'leave_type', 'applied_date', 'teacher__userprofile__department']
    search_fields = ['teacher__username', 'teacher__first_name', 'teacher__last_name', 'reason']
    readonly_fields = ['applied_date', 'hod_approval_date', 'superintendent_approval_date', 'principal_approval_date', 'rejected_date']
    date_hierarchy = 'applied_date'
    
    def teacher_name(self, obj):
        return f"👤 {obj.teacher.get_full_name() or obj.teacher.username}"
    teacher_name.short_description = "Staff Member"
    
    def leave_type_display(self, obj):
        icons = {
            'sick': '🏥',
            'casual': '😊', 
            'vacation': '✈️',
            'personal': '📝'
        }
        return f"{icons.get(obj.leave_type, '📄')} {obj.get_leave_type_display()}"
    leave_type_display.short_description = "Leave Type"
    
    def date_range(self, obj):
        return f"📅 {obj.start_date} to {obj.end_date}"
    date_range.short_description = "Date Range"
    
    def session_info(self, obj):
        return f"🕒 {obj.get_session_display()} → {obj.get_end_session_display()}"
    session_info.short_description = "Sessions"
    
    def status_display(self, obj):
        color_map = {
            'pending_hod': '#f39c12',  # Orange
            'pending_superintendent': '#f39c12',  # Orange
            'pending_principal': '#3498db',  # Blue
            'approved': '#27ae60',  # Green
            'rejected': '#e74c3c',  # Red
        }
        icons = {
            'pending_hod': '⏳',
            'pending_superintendent': '⏳',
            'pending_principal': '👑', 
            'approved': '✅',
            'rejected': '❌'
        }
        color = color_map.get(obj.status, '#000000')
        icon = icons.get(obj.status, '📄')
        return format_html(
            '<span style="color: {}; font-weight: bold;">{} {}</span>',
            color, icon, obj.get_status_display()
        )
    status_display.short_description = "Status"
    
    def days_calculated(self, obj):
        days = obj.calculate_leave_days()
        return f"📊 {days} days"
    days_calculated.short_description = "Days"
    
    # Custom change form for better display
    fieldsets = (
        ('👤 Staff Information', {
            'fields': ('teacher', 'leave_type')
        }),
        ('📅 Leave Details', {
            'fields': ('start_date', 'end_date', 'session', 'end_session', 'reason')
        }),
        ('📎 Documents', {
            'fields': ('document', 'document_name'),
            'classes': ('collapse',)
        }),
        ('🔄 Approval Status', {
            'fields': ('status',)
        }),
        ('⏰ Timeline', {
            'fields': ('applied_date', 'hod_approval_date', 'superintendent_approval_date', 'principal_approval_date', 'rejected_date'),
            'classes': ('collapse',)
        }),
        ('❌ Rejection Details (if applicable)', {
            'fields': ('rejected_by', 'rejection_reason'),
            'classes': ('collapse',)
        }),
    )

# Custom LeaveBalance Admin  
class LeaveBalanceAdmin(admin.ModelAdmin):
    list_display = ['user_display', 'year', 'total_leaves', 'leaves_taken', 'available_display', 'utilization']
    list_filter = ['year']
    search_fields = ['user__username', 'user__first_name', 'user__last_name']
    
    def user_display(self, obj):
        return f"👤 {obj.user.get_full_name() or obj.user.username}"
    user_display.short_description = "Staff Member"
    
    def available_display(self, obj):
        color = "green" if obj.available_leaves > 5 else "orange" if obj.available_leaves > 0 else "red"
        return format_html('<span style="color: {}; font-weight: bold;">{} days</span>', color, obj.available_leaves)
    available_display.short_description = "Available"
    
    def utilization(self, obj):
        if obj.total_leaves > 0:
            percentage = (obj.leaves_taken / obj.total_leaves) * 100
            color = "green" if percentage < 50 else "orange" if percentage < 80 else "red"
            return format_html(
                '<div style="background: #f0f0f0; border-radius: 10px; padding: 2px;">'
                '<div style="background: {}; width: {}px; height: 15px; border-radius: 10px;"></div>'
                '</div> {}%',
                color, percentage, round(percentage)
            )
        return "0%"
    utilization.short_description = "Utilization"

# Register models with custom admin
college_admin_site.register(Department, DepartmentAdmin)
college_admin_site.register(UserProfile, UserProfileAdmin)
college_admin_site.register(LeaveApplication, LeaveApplicationAdmin)
college_admin_site.register(LeaveBalance, LeaveBalanceAdmin)

# Also register with default admin for backup
admin.site.register(Department, DepartmentAdmin)
admin.site.register(UserProfile, UserProfileAdmin)
admin.site.register(LeaveApplication, LeaveApplicationAdmin)
admin.site.register(LeaveBalance, LeaveBalanceAdmin)

# Add reset balances action to the default admin too
def reset_balances_action(modeladmin, request, queryset):
    current_year = date.today().year
    staff_users = User.objects.filter(
        userprofile__user_type__in=['teaching', 'non_teaching']
    )
    
    reset_count = 0
    for user in staff_users:
        LeaveBalance.objects.update_or_create(
            user=user,
            year=current_year,
            defaults={'total_leaves': 15.0, 'leaves_taken': 0.0}
        )
        reset_count += 1
    
    messages.success(request, f'✅ Successfully reset leave balances for {reset_count} staff members for year {current_year}!')
reset_balances_action.short_description = "🔄 Reset ALL leave balances for new academic year"

# Add the action to LeaveBalance admin
LeaveBalanceAdmin.actions = [reset_balances_action]