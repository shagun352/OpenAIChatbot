import json
from django.views.decorators.csrf import csrf_exempt
import re
import html
import random
from urllib.parse import unquote
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.views import View
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.template.loader import render_to_string
from django.contrib.auth.decorators import login_required, user_passes_test
from django.http import JsonResponse
from django.db.models import Q, Value, F
from django.db.models.functions import Concat
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.contrib.sessions.models import Session
from django.utils.timezone import now
from django.contrib.auth.mixins import LoginRequiredMixin
from allauth.socialaccount.models import SocialAccount
from RovieApp.models import RovieUser
from django.contrib import messages
from django.conf import settings
from django.core.mail import send_mail
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from RovieGoogleDrive.models import ThreadModel, ThreadQAResponse, TokenUsage
from .serializers import SignupSerializer
from .models import Policies, TermsAndConditions, ChatBotColor
from datetime import timedelta, date
from django_celery_beat.models import PeriodicTask


# Create your views here.
def is_admin(user):
    return user.is_staff


class Home(LoginRequiredMixin, View):

    login_url = 'admin_login'

    def get(self, request):
        return render(request, 'index.html')


class AdminEmployee(View):

    def get(self, request):
        return render(request, 'admin_employee.html')


class AdminPolicies(View):

    def get(self, request):
        return render(request, 'admin_policies.html')


class EditPolicy(View):

    def get(self, request):
        return render(request, 'edit_policy.html')


class AdminChangePassword(View):
    def get(self, request):
        return render(request, 'change_password.html')

    def post(self, request):
        # Get the password fields from the form
        old_password = request.POST.get('old_password')
        password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')
        user = None

        errors = {}

        # Validation
        if not old_password:
            errors['current_password'] = 'Please enter the Old Password'
        if password == '':
            errors['new_password'] = 'Please enter the New Password'
        if confirm_password == '':
            errors['confirm_password'] = 'Please enter the Confirm Password'
        if password != confirm_password:
            errors['new_password'] = 'Passwords do not match'
            errors["confirm_password"] = 'Passwords do not match'

        # Password strength validation
        if not errors and (len(password) < 8 or not re.search(r'[A-Z]', password) or not re.search(r'[a-z]', password)
                           or not re.search(r'[0-9]', password)):
            errors["new_password"] = 'Password must be at least 8 characters long, with at least one uppercase letter, one lowercase letter, and one number.'
        if not errors:
            # Authenticate with the old password to confirm it is correct
            user = authenticate(
                request, username=request.user.email, password=old_password)
            if user is None:
                errors["current_password"] = 'The current password is incorrect'

        # Check if the old and new passwords are the same
        if user and user.check_password(password):

            errors["current_password"] = "Old & New Passwords cannot be the same. Please enter a different password."

        if not errors:

            user.set_password(password)
            user.save()
            # Keep the user logged in after password change
            update_session_auth_hash(request, user)
            login(request, user)  # Log the user back in after password change
            messages.success(request, "Password successfully changed.")
            # Redirect to the same page after successful change
            return redirect('change_password')

        # If there were errors, render the form again with error messages
        context = {
            'errors': errors,
            'new_password': password,
            'current_password': old_password,
            'confirm_password': confirm_password,
        }
        return render(request, 'change_password.html', context)


class AdminChat(LoginRequiredMixin, View):

    login_url = 'admin_login'

    def get(self, request, id):
        thread = ThreadQAResponse.objects.filter(chat_room_id=id)

        query_count = thread.exclude(query__isnull=True).count()
        answer_count = thread.exclude(response__isnull=True).count()
        total_count = query_count+answer_count
        context = {
            'thread': thread,
            'unique_thread': thread[0],
            'total_count': total_count,
            'stars': range(1, 6),
            'last_thread': thread.order_by('-response_created_at').first()
        }
        return render(request, 'admin_chat.html', context)


class ThreadsView(View):
    def get(self, request):
        return render(request, 'thread_view.html')


class AdminNotificationIsReadOrNot(View):
    def get(self, request):
        get_all_deleted_Thread = ThreadModel.objects.filter(
            is_deleted=True).order_by('-deleted_at')
        notification = RovieUser.objects.get(email=request.user)

        page_number = request.GET.get('page', 1)
        paginator = Paginator(get_all_deleted_Thread, 10)
        try:
            paginated_threads = paginator.get_page(page_number)
        except EmptyPage:
            paginated_threads = paginator.get_page(paginator.num_pages)
        except PageNotAnInteger:
            paginated_threads = paginator.get_page(1)

        context = {
            'get_all_deleted_Thread': paginated_threads,
            'notification': notification

        }

        return render(request, 'admin_notification.html', context)

    def post(self, request):
        notification = RovieUser.objects.get(email=request.user)
        get_all_deleted_Thread = ThreadModel.objects.filter(
            is_deleted=True).order_by('-deleted_at')

        # pagination logic
        page_number = request.GET.get('page', 1)
        paginator = Paginator(get_all_deleted_Thread, 10)
        try:
            paginated_threads = paginator.get_page(page_number)
        except EmptyPage:
            paginated_threads = paginator.get_page(paginator.num_pages)
        except PageNotAnInteger:
            paginated_threads = paginator.get_page(1)

        context = {
            'get_all_deleted_Thread': paginated_threads,
            'notification': notification

        }

        if notification:
            notification.is_notification_read_admin = True
            notification.save()  # Save changes
            return render(request, 'admin_notification.html', context)
        return render(request, 'admin_notification.html', context)


class ViewEmployee(View):

    def get(self, request, employee_id):
        # Retrieve the employee based on the provided ID
        employee = get_object_or_404(RovieUser, id=employee_id)

        get_tab = request.GET.get('tab', 'active')
        # Retrieve threads based on the tab
        if get_tab == 'deleted':
            threads = ThreadModel.objects.filter(
                user=employee, is_active=True, is_deleted=True)
        elif get_tab == 'closed':
            threads = ThreadModel.objects.filter(
                user=employee, is_active=True, is_rating_done=True)

        else:  # Active or other threads
            threads = ThreadModel.objects.filter(
                user=employee, is_active=True, is_deleted=False)

        # pagination logic
        page_number = request.GET.get('page', 1)
        paginator = Paginator(threads, 10)
        try:
            paginated_threads = paginator.get_page(page_number)
        except EmptyPage:
            paginated_threads = paginator.get_page(paginator.num_pages)
        except PageNotAnInteger:
            paginated_threads = paginator.get_page(1)

        context = {
            'employee': employee,
            'get_employee_thread': paginated_threads,
            'stars': range(1, 6),
            'get_tab': get_tab,

        }
        return render(request, 'view_employee.html', context)


class LoginEmail(View):

    def get(self, request):
        return render(request, 'login_email.html')


class ResetEmail(View):

    def get(self, request):
        return render(request, 'reset_email.html')


class AdminLogin(View):

    def get(self, request):
        return render(request, 'login_admin.html')

    def post(self, request):
        email = request.POST.get('email', "").strip()
        password = request.POST.get('password', "").strip()

        errors = {}
        context = {"email": email, "password": password, "errors": errors}
        if not email.strip():
            errors['email'] = 'Please enter email'

        if not password.strip():
            errors['password'] = 'Please enter password'

        if errors:
            return render(request, 'login_admin.html', context)

        user = authenticate(request, email=email, password=password)
        if (user is not None) and (user.is_staff or user.is_superuser):
            login(request, user)
            return redirect("dashboard")
            # return render(request, 'admin_dashboard.html', context)

        else:
            # Handle invalid credentials (either email or password is incorrect)
            if not RovieUser.objects.filter(email=email).exists():
                errors['email'] = 'User does not exists'
            else:
                errors['password'] = 'Please enter the correct password'

        return render(request, 'login_admin.html', context)


class AdminForgot(View):

    def get(self, request):
        return render(request, 'forgot_admin.html')

    def post(self, request):
        email = request.POST.get("email", None)
        errors = {}
        context = {}
        if not email.strip():
            errors["email"] = "Email is required"
        elif not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
            errors["emailforgot_admin"] = "Invalid email address format."
        user = RovieUser.objects.filter(email=email).first()
        if not errors and not user:
            errors["email"] = "No user exists"
        if (not errors and user) and (not user.is_staff
                                      and not user.is_superuser):
            errors["email"] = "No user exists"
        if not errors:
            otp = random.randint(1000, 9999)

            send_mail(
                'Verify your email',
                f'Your verification code is {otp}',
                settings.EMAIL_HOST_USER,
                [email],
                fail_silently=False,
            )
            request.session['user_id'] = user.id
            user.otp = otp
            user.save()
            url = reverse('verify_otp')
            request.session['email'] = email
            return redirect(f'{url}?email={email}')
        context["errors"] = errors
        context["email"] = email
        return render(request, "forgot_admin.html", context)


class AdminVerifyOtp(View):

    def get(self, request):
        email = request.GET.get("email", "")
        return render(request, 'code_admin.html', context={"email": email})

    def post(self, request):
        context = {}
        errors = {}
        otp1 = request.POST.get('otp1', None)
        otp2 = request.POST.get('otp2', None)
        otp3 = request.POST.get('otp3', None)
        otp4 = request.POST.get('otp4', None)
        email = request.POST.get("email")

        context["otp1"] = otp1
        context["otp2"] = otp2
        context["otp3"] = otp3
        context["otp4"] = otp4
        context["email"] = email
        if not all((otp1, otp2, otp3, otp4)):
            errors["otp"] = "OTP is required"
            context["errors"] = errors
            return render(request, "code_admin.html", context)
        otp = f"{otp1}{otp2}{otp3}{otp4}"
        user_otp = RovieUser.objects.filter(otp=otp, email=email)
        if user_otp:
            return render(request, 'reset_password.html', context)
        else:
            context["errors"] = errors
            errors["otp"] = "Please enter correct otp"
            return render(request, "code_admin.html", context)


class Home_admin(LoginRequiredMixin, View):

    login_url = 'admin_login'

    def get(self, request):
        return render(request, 'admin_dashboard.html')


class Home_reset(View):

    def get(self, request):
        email = request.GET.get("email", "").strip()
        return render(request, 'reset_password.html', context={'email': email})

    def post(self, request):
        password = request.POST.get("password", "").strip()
        email = request.POST.get("email", "").strip()
        confirm_password = request.POST.get("confirm_password", "").strip()
        errors = {}
        context = {}

        if not email:
            errors["global"] = "Invalid request. Please try again."
        user = None
        if email:
            user = RovieUser.objects.filter(email=email).first()

            if not user:
                errors["global"] = "Invalid request. Please try again."
        if not password and not errors:
            errors["password"] = "New password is required"
        if not confirm_password and not errors.get("global", ""):
            errors["confirm_password"] = "Confirm password is required"
        if password and confirm_password and password != confirm_password:
            errors["password"] = "Password do not match"
        if not errors:
            try:
                validate_password(password)
            except ValidationError as e:
                errors['password'] = " ".join(e.messages)
        if not errors and user:

            user.set_password(password)
            user.save()
            return redirect('admin_login')
        context["errors"] = errors
        context["password"] = password
        context["confirm_password"] = confirm_password
        context["email"] = email

        return render(request, "reset_password.html", context)


class AdminLogout(View):

    def get(self, request):
        logout(request)
        return redirect("admin_login")


class CreateEmployee(View):

    def post(self, request):

        return redirect("admin_employee")


class SignupAPIView(APIView):

    def post(self, request):

        serializer = SignupSerializer(data=request.data)

        if serializer.is_valid():
            user = serializer.save()
            email = user.email
            password = serializer.validated_data["password"]
            # send mail
            context = {'email': email, 'password': password}
            email_body = render_to_string('login_email.html', context)
            send_mail(
                'Welcome to Rovi',
                "Welcome to Rovi! Your account has been created successfully.",
                settings.EMAIL_HOST_USER,
                [email],
                html_message=email_body,
                fail_silently=False,
            )

            return Response({"message": "User created successfully!"},
                            status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# Only allow staff users (admins)

# Redirect to 'admin_login' if not logged in
@login_required(login_url='admin_login')
# Ensure the user is an admin
@user_passes_test(is_admin, login_url='admin_login')
def employee_list(request):

    search_query = request.GET.get('search', '')
    search_query = unquote(search_query)
    sort_by = request.GET.get('sort_by', '-id')
    edit_msg = request.GET.get('edit_msg', False)
    google_user_ids = SocialAccount.objects.filter(
        provider='google').values_list('user_id', flat=True)
    notification = RovieUser.objects.filter(email=request.user).first()

    employees = RovieUser.objects.filter(
        is_staff=False,
        is_deleted=False
    ).annotate(
        full_name=Concat('first_name', Value(' '), 'last_name')
    ).order_by('-id')
    if search_query:
        employees = employees.filter(
            Q(first_name__icontains=search_query) |
            Q(last_name__icontains=search_query) |
            Q(email__icontains=search_query) |
            Q(phone_number__icontains=search_query) |
            Q(full_name__icontains=search_query)

        )
    if sort_by:
        employees = employees.order_by('-id')

    paginator = Paginator(employees, 10)
    page_number = request.GET.get('page', 1)

    try:
        page_obj = paginator.get_page(page_number)
    except PageNotAnInteger:
        page_obj = paginator.get_page(1)
    except EmptyPage:
        page_obj = paginator.get_page(paginator.num_pages)

    return render(request, 'admin_employee.html', {'page_obj': page_obj, 'search_query': search_query, 'sort_by': sort_by, "edit_msg": edit_msg, 'notification': notification})


class ToggleEmployeeStatus(APIView):
    def post(self, request, employee_id):
        employee = get_object_or_404(RovieUser, id=employee_id)
        employee.is_active = not employee.is_active
        employee.save()
        sessions = Session.objects.filter(expire_date__gte=now())
        for session in sessions:
            session_data = session.get_decoded()
            if session_data.get('_auth_user_id') == str(employee.id):
                session.delete()
        return Response({'status': 'success', 'is_active': employee.is_active})


def edit_employee(request, employee_id):
    employee = get_object_or_404(RovieUser, id=employee_id)
    errors = {}

    if request.method == 'POST':

        first_name = request.POST.get('first_name', '')
        last_name = request.POST.get('last_name', '')
        email = request.POST.get('email', '')
        position = request.POST.get('postion', '')
        location = request.POST.get('location', '')
        img = request.FILES.get('img')

        phone_number = request.POST.get('phone_number')

        country_code = request.POST.get('phone_code')

        password = request.POST.get('password')
        image_removed = request.POST.get('image_removed') == 'true'

        # Validate fields

        if not first_name.strip():
            errors['first_name'] = ['First name is required.']
        elif len(first_name) > 30:
            errors['first_name'] = [
                'firstname should not be greatear than 30 characters']
        elif not first_name.isalpha():
            errors['first_name'] = [
                'firstname consist of alphabetic characters']

        if not last_name.strip():
            errors['last_name'] = ['Lastname is required.']
        elif len(last_name) > 30:
            errors['last_name'] = [
                'lastname should not be greatear than 30 characters']
        elif not last_name.isalpha():
            errors['last_name'] = ['lastname consist of alphabetic characters']
        if not email.strip():
            errors['email'] = ['Email is required.']
        elif not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
            errors["email"] = ['Invalid email address format']
        words = location.strip().split()
        if not position.strip():
            errors['position'] = ['Position is required.']
        elif len(words) > 10:
            errors['position'] = ['Maximum words of position is 10']

        if not location.strip():
            errors['location'] = ['Location is required.']

        elif len(words) > 10:
            errors['location'] = ['Maximum words of location is 10']

        if email and RovieUser.objects.exclude(id=employee.id).filter(email=email).exists():
            errors['email'] = [
                'This email is already in use by another employee.']

        if phone_number and not phone_number.isdigit():
            errors['phone_number'] = [
                'Phone number must consist of digits only.']
        elif phone_number and len(phone_number) < 7 or len(phone_number) > 15:
            errors['phone_number'] = [
                'Phone number must be between 7 and 15 digits.']

        if password:
            if len(password) < 8 or not any(char.isdigit() for char in password) or not any(char.islower() for char in password) or not any(char.isupper() for char in password) or not any(char in "!@#$%^&*(),.?\":{}|<>" for char in password):
                errors['password'] = [
                    'Password must be at least 8 characters long, with at least one uppercase letter, one lowercase letter, and one number.']
        # if image_removed and not img:
        #     errors['image'] = ['Please upload an image file to proceed']

        # If validation errors exist, return them
        if errors:
            return JsonResponse({'success': False, 'errors': errors})

        # Save updated employee data
        employee.first_name = first_name
        employee.last_name = last_name
        employee.email = email
        employee.postion = position
        employee.location = location
        employee.phone_number = phone_number
        employee.country_code = country_code
        if password:
            employee.set_password(password)

        # Save the new image if uploaded
        if img:
            employee.img = img

        try:
            employee.save()
            return JsonResponse({'success': True})
        except ValidationError as e:
            return JsonResponse({'success': False, 'errors': {'general': [str(e)]}})

    return JsonResponse({'success': False, 'errors': {'general': ['Invalid request method.']}})


def delete_user_image(request, id):
    user = RovieUser.objects.get(id=id)
    if user:
        user.img.delete()
        user.save()
    return JsonResponse({'success': True})


class PolicyAPIView(LoginRequiredMixin, APIView):

    login_url = 'admin_login'

    def get(self, request):
        context = {}
        policies = Policies.objects.first()
        notification = RovieUser.objects.get(email=request.user)
        context["policies"] = policies
        context['notification'] = notification
        return render(request, "admin_policies.html", context)

    def post(self, request):
        context = {}
        content = request.POST.get("content")

        content = html.unescape(content)

        policies = Policies.objects.first()
        if policies:
            policies.content = content
            policies.user = request.user
            policies.save()
        else:
            policies = Policies.objects.create(
                content=content,
                user=request.user
            )
            context["policies"] = policies
        return redirect('admin_policy')


class TermsAndConditionsAPIView(APIView):

    def get(self, request):
        context = {}
        tac = TermsAndConditions.objects.first()
        context["tac"] = tac
        return render(request, "admin_tacs.html", context)

    def post(self, request):
        context = {}
        content = request.POST.get("content")

        content = html.unescape(content)

        tac = TermsAndConditions.objects.first()
        if tac:
            tac.content = content
            tac.user = request.user
            tac.save()
        else:
            tac = TermsAndConditions.objects.create(
                content=content,
                user=request.user
            )
            context["tac"] = tac
        return redirect('admin_tac')


class EditPolicyAPIView(APIView):

    def get(self, request):
        context = {}
        policies = Policies.objects.first()
        context["policies"] = policies
        return render(request, "edit_policy.html", context)


class EditTermsAndConditionsAPIView(APIView):

    def get(self, request):
        context = {}
        tac = TermsAndConditions.objects.first()
        context["tac"] = tac
        return render(request, "edit_tac.html", context)


class ResendOtp(View):

    def post(self, request):
        errors = {}
        email = request.session.get('email')

        otp = random.randint(1000, 9999)
        user = RovieUser.objects.get(email=email)
        context = {'title': "", 'otp': otp}
        email_body = render_to_string('reset_email.html', context)

        send_mail(
            'Verify your email',
            '',
            settings.EMAIL_HOST_USER,
            [email],
            html_message=email_body,
            fail_silently=False,
        )
        user.otp = otp
        user.save()

        # Optionally, you could display a success message
        return render(request, 'code_admin.html', {'success': 'OTP sent successfully.', 'email': email})


class SoftDeleteUser(View):
    '''
    soft deleted users
    '''

    def post(self, request, id):
        user = get_object_or_404(RovieUser, id=id)
        errors = {}
        if not request.user.is_staff:
            errors['user'] = 'You are not an authenticated user'
        user.soft_delete()
        self.logout_user_sessions(user)
        messages.success(
            request, f'User {user.first_name} has been deleted successfully.')
        return redirect('admin_employee')

    def logout_user_sessions(self, user):
        '''
        Logs out all active sessions for the given user
        '''
        for session in Session.objects.all():
            session_data = session.get_decoded()
            user_id = session_data.get('_auth_user_id')
            if str(user_id) == str(user.id):  # Match user ID with session
                session.delete()


class AdminProfile(LoginRequiredMixin, View):

    login_url = 'admin_login'

    def get(self, request):
        return render(request, 'admin_profile.html')


class AdminThreadsIndex(LoginRequiredMixin, View):
    '''
    view to display thread
    '''

    login_url = 'admin_login'

    def get(self, request):
        '''
        get method to get employee and thread data
        '''

        get_all_users_and_thread = ThreadModel.objects.filter(
            is_active=True).order_by('-created_at')
        notification = RovieUser.objects.get(email=request.user)

        # staus tab logic
        status_filter = request.GET.get('status')
        if status_filter and status_filter.lower() != 'all':
            get_all_users_and_thread = get_all_users_and_thread.filter(
                status__iexact=status_filter)

        # searching logic
        search_query = request.GET.get('search')
        if search_query:
            get_all_users_and_thread = get_all_users_and_thread.annotate(
                full_name=Concat(F('user__first_name'),
                                 Value(' '), F('user__last_name'))
            ).filter(
                Q(rating__icontains=search_query) |
                Q(user__first_name__icontains=search_query) |
                Q(user__last_name__icontains=search_query) |
                Q(full_name__icontains=search_query) |  # Full name search
                Q(user__email__icontains=search_query) |
                Q(status__icontains=search_query)
            )
        # sorting logic
        sort = request.GET.get('sort')
        if sort:
            today = now()
            if sort == 'Last 7 Days':
                get_all_users_and_thread = get_all_users_and_thread.filter(
                    created_at__gte=today - timedelta(days=7))
            elif sort == 'Last 30 Days':
                get_all_users_and_thread = get_all_users_and_thread.filter(
                    created_at__gte=today - timedelta(days=30))
            elif sort == 'Last 60 Days':
                get_all_users_and_thread = get_all_users_and_thread.filter(
                    created_at__gte=today - timedelta(days=60))
            elif sort == 'Older than 60 Days':
                get_all_users_and_thread = get_all_users_and_thread.filter(
                    created_at__lt=today - timedelta(days=60))

        # pagination logic
        page_number = request.GET.get('page', 1)
        paginator = Paginator(get_all_users_and_thread, 10)
        try:
            paginated_threads = paginator.get_page(page_number)
        except EmptyPage:
            paginated_threads = paginator.get_page(paginator.num_pages)
        except PageNotAnInteger:
            paginated_threads = paginator.get_page(1)

        context = {
            "get_all_users_and_thread": paginated_threads,
            "stars": range(1, 6),
            'search_query': search_query,
            "status_filter": status_filter,
            'sort': sort,
            'notification': notification
        }
        return render(request, 'admin_threads_index.html', context)


class AdminEditDetails(View):
    """
    View to handle editing admin details.
    """

    def post(self, request):
        """
        Handle editing the admin details via POST method.
        """
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        location = request.POST.get('location', '').strip()
        profile_image = request.FILES.get('image')

        image_removed = request.POST.get('image_removed') == 'true'

        errors = {}

        # Validate first name
        if not first_name:
            errors['first_name'] = ['First name is required.']
        elif len(first_name) > 30:
            errors['first_name'] = ['First name cannot exceed 30 characters.']
        elif not all(char.isalpha() or char.isspace() for char in first_name):
            errors['first_name'] = [
                'First name must contain only alphabetic characters.'
            ]

        # Validate last name
        if not last_name:
            errors['last_name'] = ['Last name is required.']
        elif len(last_name) > 30:
            errors['last_name'] = ['Last name cannot exceed 30 characters.']
        elif not all(char.isalpha() or char.isspace() for char in last_name):
            errors['last_name'] = [
                'Last name must contain only alphabetic characters.'
            ]

        # Validate location
        if not location:
            errors['location'] = ['Location is required.']
        elif len(location.split()) > 10:
            errors['location'] = ['Location cannot exceed 10 words.']

        # Validate profile image
        # if image_removed and not profile_image:
        #     errors['image'] = ['Please upload an image.']

        # Return errors if validation fails
        if errors:
            return JsonResponse({'errors': errors}, status=400)

        # Save user details
        user = request.user
        user.first_name = first_name
        user.last_name = last_name
        user.location = location

        if profile_image:
            user.img = profile_image

        user.save()

        return JsonResponse({'success': True})


class AdminDeleteImage(LoginRequiredMixin, View):
    def post(self, request):
        user = request.user
        if user.img:
            user.img.delete()
            user.save()
            return JsonResponse({"message": "Image deleted successfully"}, status=200)
        return JsonResponse({"error": "No image found"}, status=400)


@csrf_exempt
def update_rating(request):
    if request.method == 'POST':
        data = json.loads(request.body)
        employee_id = data.get('employeeId')
        status = data.get('status')
        # Update the employee's rating in the database
        try:
            employee = ThreadModel.objects.get(id=employee_id)
            employee.status = status
            employee.save()
            return JsonResponse({'status': 'success', 'message': 'Rating updated successfully'})
        except ThreadModel.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': 'Employee not found'}, status=404)

    return JsonResponse({'status': 'error', 'message': 'Invalid request method'}, status=400)


class AdminRateThread(View):
    '''
    view to handle rating given by employee
    '''

    def get(self, request):
        '''
        get method to render to index page
        '''
        return render(request, 'admin-chat')

    def post(self, request):
        '''
        post method to save rating and handle room id
        '''

        rating_points = request.POST.get('rating')

        room_id = request.POST.get('room_id')

        try:
            get_room_id = ThreadModel.objects.get(id=room_id)
            if get_room_id:
                get_room_id.rating = rating_points
                get_room_id.is_rating_done = True
                get_room_id.rating_by = 'Admin'
                get_room_id.save()
        except ThreadModel.DoesNotExist:
            print(f"ThreadModel with ID {room_id} does not exist.")
        # return redirect(f'/admin-chat/?{room_id}')
        return redirect(f'/admin-chat/{room_id}/')


class Dashboard(APIView):
    def get(self, request):
        # Aggregating total statistics
        user = request.user
        notification = RovieUser.objects.get(email=user)
        total_messages = ThreadQAResponse.get_message_statistics()
        total_avg_rating = ThreadModel.get_rating_statistics()

        total_active_users = RovieUser.get_active_user_statistics()

        # Fetch threads with created_at date formatting
        threads = ThreadModel.objects.all().values('created_at')
        threads = [
            {'created_at': thread['created_at'].strftime('%Y-%m-%d %H:%M:%S')}
            for thread in threads
        ]
        # Get total tokens for all users
        total_tokens = TokenUsage.get_all_users_total_tokens()
        total_chatgpt_today = total_tokens["total_chatgpt_today"]
        total_embedding_today = total_tokens["total_embedding_today"]
        total_chatgpt_token = total_tokens["total_chatgpt_previous"] + \
            total_tokens["total_chatgpt_today"]
        total_embedding_token = total_tokens["total_embedding_previous"] + \
            total_tokens["total_embedding_today"]
        total_chatgpt_yesterday = total_tokens["total_chatgpt_yesterday"]
        total_embedding_yesterday = total_tokens["total_embedding_yesterday"]

        total_cost = TokenUsage.get_calculate_total_cost_statistics(
            total_chatgpt_token,
            total_embedding_token,
            total_chatgpt_yesterday,
            total_embedding_yesterday,
            total_chatgpt_today,
            total_embedding_today
        )
        project_cost = TokenUsage.get_calculate_project_cost_statistics(
            total_chatgpt_token,
            total_embedding_token,
            total_chatgpt_yesterday,
            total_embedding_yesterday,
            total_chatgpt_today,
            total_embedding_today
        )
        context = {
            "messages_data": total_messages,
            "rating_data": total_avg_rating,
            "users_data": total_active_users,
            "threads": threads,
            "total_cost": total_cost,
            "project_cost": project_cost,
            'notification': notification
        }
        return render(request, 'admin_dashboard.html', context)


class AdminIntercationFeedback(View):

    '''
    class based view to handle admin interaction
    '''

    def post(self, request):
        '''
        post method to handle thread id feedback
        '''

        get_thread_id = request.POST.get('room_id')
        feedback = request.POST.get('feedback')
        request.session["feedback"] = feedback

        if len(feedback) > 250:
            messages.error(request, 'feedback is less than 250 characters')
            return redirect(f'/admin-chat/{get_thread_id}/')
        if not feedback.strip():
            messages.error(request, 'Please enter the feedback')
            return redirect(f'/admin-chat/{get_thread_id}/')
        thread_id = ThreadModel.objects.get(id=get_thread_id)
        if thread_id:
            thread_id.interaction_feedback = feedback
            thread_id.save()
            request.session.pop('feedback', None)
        return redirect(f'/admin-chat/{get_thread_id}/')


class UpdateChatbot(View):
    '''
    View to handle update chatbot
    '''

    def get(self, request):
        chatbot_id = 1  # Assuming there's only one chatbot
        chatbot = ChatBotColor.objects.filter(id=chatbot_id).first()

        chatbot_color = chatbot.logo_color if chatbot else "#FFFFFF"

        return render(request, 'update_chatbot.html', {"chatbot_color": chatbot_color})

    def post(self, request):
        try:
            data = json.loads(request.body)  # Get JSON data from request
            chatbot_id = data.get("chatbot_id", 1)  # Default chatbot ID
            new_color = data.get("color")  # Get the new color

            if not new_color:
                return JsonResponse({"success": False, "message": "No color provided"})

            chatbot, created = ChatBotColor.objects.get_or_create(
                id=chatbot_id,
                defaults={"logo_color": new_color}
            )

            if not created:
                chatbot.logo_color = new_color
                chatbot.save()

            return JsonResponse({"success": True, "message": "Color updated successfully!", "logo_color": chatbot.logo_color})

        except json.JSONDecodeError:
            return JsonResponse({"success": False, "message": "Invalid JSON format"})


class EmployeeDeleteImage(LoginRequiredMixin, View):
    def post(self, request, id):

        employee_id = id

        try:
            user = RovieUser.objects.get(id=employee_id)

            if user.img:
                user.img.delete()

            user.save()

            return JsonResponse({"message": "Image reset to default successfully"}, status=200)

        except RovieUser.DoesNotExist:
            return JsonResponse({"error": "User not found"}, status=404)


class AdminSettings(View):
    def get(self, request):
        tasks = PeriodicTask.objects.values(
            "name", "last_run_at").exclude(name='celery.backend_cleanup')

        formatted_tasks = []
        for task in tasks:
            utc_time = task["last_run_at"]
            if utc_time:

                # Example: 12-Jan-2024, 12:23 PM
                formatted_time = utc_time.strftime("%d-%b-%Y, %I:%M %p")
            else:
                formatted_time = "Not yet executed"

            formatted_tasks.append(
                {"name": task["name"], "last_run_at": formatted_time})

        print(formatted_tasks, "ttttttttttttttttttttttt")

        return render(request, 'admin_settings.html', {"tasks": formatted_tasks})
