'''
views
'''

# Standard Library Imports
import random
import re
from uuid import UUID
from datetime import datetime, timedelta

# Django Core Imports
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.mail import send_mail
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse, reverse_lazy
from django.utils.timezone import now
from django.views import View
from django.http import JsonResponse
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
# Third-Party Imports
from allauth.account.views import AccountInactiveView
from django.contrib.messages import get_messages

# Local App Imports
from RovieAdminApp.models import Policies, TermsAndConditions, ContactUs
from RovieGoogleDrive.models import ThreadModel
from .models import RovieUser


class Home(LoginRequiredMixin, View):
    '''view to handle index page'''
    login_url = reverse_lazy('login_employee')

    def get(self, request):
        '''get method '''
        user = request.user
        room_id = request.GET.get('room_id')
        notification = RovieUser.objects.get(email=request.user)

        today = datetime.today()
        yesterday = today - timedelta(days=1)
        # Check if room_id is passed in the URL
        if room_id:
            try:
                valid_room_id = UUID(room_id)
                try:
                    current_room = ThreadModel.objects.get(
                        id=valid_room_id, user=user, is_active=True, is_deleted=False)
                except ThreadModel.DoesNotExist:

                    return redirect('new_employee_chat')
            except ValueError:
                return redirect('new_employee_chat')
        else:
            # Default to the last inactive room or create a new one if none exist
            current_room = ThreadModel.objects.filter(
                user=user, is_active=False, is_deleted=False).last()
            if not current_room:
                current_room = ThreadModel.objects.create(
                    user=user,
                    title=f"{user}_chat_room",
                    is_active=False
                )

        # Retrieve all active chat rooms for the user
        chat_rooms = ThreadModel.objects.filter(user=user, is_active=True)
        today_rooms = ThreadModel.objects.filter(user=user, is_active=True,
                                                 created_at__date=today.date(), is_deleted=False
                                                 ).distinct()

        yesterday_rooms = ThreadModel.objects.filter(user=user, is_active=True,
                                                     created_at__date=yesterday.date(), is_deleted=False
                                                     ).distinct()
        previous_rooms = ThreadModel.objects.filter(user=user, is_deleted=False, is_active=True).exclude(
            created_at__date__in=[today.date(), yesterday.date()]
        ).distinct()

        return render(request, 'index.html', {
            'chat_rooms': chat_rooms,
            'current_room': current_room,
            'room_id': current_room.id,
            'today_rooms': today_rooms,
            'yesterday_rooms': yesterday_rooms,
            'previous_rooms': previous_rooms,
            'is_rating_done': current_room.is_rating_done,
            'notification': notification



        })

    def post(self, request):
        '''post request'''
        user = request.user
        action = request.POST.get('action')
        if action == 'create_room':
            existing_room = ThreadModel.objects.filter(
                user=user, is_active=False).first()

            if existing_room:
                return redirect(f'{reverse("index")}?room_id={existing_room.id}')

            # Create a new chat room and reset any existing room_id
            new_room = ThreadModel.objects.create(
                user=user,
                title='New Chat',
                is_active=False
            )
            return redirect(f'{reverse("index")}?room_id={new_room.id}')
        # Redirect back without a room_id if no action
        return redirect('index')


class HomeChat(LoginRequiredMixin, View):
    '''view to handle index page'''
    login_url = reverse_lazy('login_employee')

    def get(self, request):
        '''get method '''
        user = request.user
        room_id = request.GET.get('room_id')
        notification = RovieUser.objects.get(email=request.user)

        today = datetime.today()
        yesterday = today - timedelta(days=1)
        # Check if room_id is passed in the URL
        if room_id:
            try:
                valid_room_id = UUID(room_id)
                try:
                    current_room = ThreadModel.objects.get(
                        id=valid_room_id, user=user, is_active=True, is_deleted=False)
                except ThreadModel.DoesNotExist:

                    return redirect('new_employee_chat')
            except ValueError:
                return redirect('new_employee_chat')
        else:
            # Default to the last inactive room or create a new one if none exist
            current_room = ThreadModel.objects.filter(
                user=user, is_active=False, is_deleted=False).last()
            if not current_room:
                current_room = ThreadModel.objects.create(
                    user=user,
                    title=f"{user}_chat_room",
                    is_active=False
                )

        # Retrieve all active chat rooms for the user
        chat_rooms = ThreadModel.objects.filter(user=user, is_active=True)
        today_rooms = ThreadModel.objects.filter(user=user, is_active=True,
                                                 created_at__date=today.date(), is_deleted=False
                                                 ).distinct()

        yesterday_rooms = ThreadModel.objects.filter(user=user, is_active=True,
                                                     created_at__date=yesterday.date(), is_deleted=False
                                                     ).distinct()
        previous_rooms = ThreadModel.objects.filter(user=user, is_deleted=False, is_active=True).exclude(
            created_at__date__in=[today.date(), yesterday.date()]
        ).distinct()

        first_five_rooms = ThreadModel.objects.filter(
            user=user, is_active=True, is_deleted=False).distinct().order_by('-created_at')[:5]
        remaining_rooms = ThreadModel.objects.filter(
            user=user, is_active=True, is_deleted=False).distinct().order_by('-created_at')[5:]

        return render(request, 'new_employee_chat.html', {
            'chat_rooms': chat_rooms,
            'current_room': current_room,
            'room_id': current_room.id,
            'today_rooms': today_rooms,
            'yesterday_rooms': yesterday_rooms,
            'previous_rooms': previous_rooms,
            'is_rating_done': current_room.is_rating_done,
            'notification': notification,

            'first_five_rooms': first_five_rooms,
            'remaining_rooms': remaining_rooms,



        })

    def post(self, request):
        '''post request'''
        user = request.user
        action = request.POST.get('action')
        if action == 'create_room':
            existing_room = ThreadModel.objects.filter(
                user=user, is_active=False).first()

            if existing_room:
                return redirect(f'{reverse("index")}?room_id={existing_room.id}')

            # Create a new chat room and reset any existing room_id
            new_room = ThreadModel.objects.create(
                user=user,
                title='New Chat',
                is_active=False
            )
            return redirect(f'{reverse("new_employee_chat")}?room_id={new_room.id}')
        # Redirect back without a room_id if no action
        return redirect('new_employee_chat')


class EmployeePrivacy(View):
    def get(self, request):
        context = {}
        p = Policies.objects.first()
        context['p'] = p
        return render(request, 'employee_privacy.html', context)


class EmployeeTerms(View):
    def get(self, request):
        context = {}
        tac = TermsAndConditions.objects.first()
        context['tac'] = tac
        return render(request, 'employee_terms.html', context)


class EmployeeContact(View):
    def get(self, request):
        user = request.user

        return render(request, 'employee_contact.html', {'user': user})

    def post(self, request):
        # Extract form data from request.POST
        name = request.POST.get('name').strip()
        email = request.POST.get('email').strip()
        message = request.POST.get('message').strip()

        # Dictionary to store field-specific error messages
        errors = {}
        if not name:
            errors['name'] = 'Name is required.'
        if name and len(name) > 50:
            errors['name'] = 'Name can only be 50 character long.'
        if not email:
            errors['email'] = 'Email is required.'
        if email and not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
            errors["email"] = 'Invalid email address format'
        if not message:
            errors['message'] = 'Message is required.'

        # If there are any errors, render the form with error messages
        if errors:
            context = {'errors': errors, "email": email,
                       "name": name, "message": message}
            return render(request, 'employee_contact.html', context)

        # Optional: Send an email (customize this as needed)
        try:
            send_mail(
                subject=f"Contact Form Submission from {name}",
                message=message,
                from_email=email,
                recipient_list=[settings.EMAIL_HOST_USER],
                fail_silently=False,
            )
            context = {'success': 'Your message has been sent successfully!'}
        except Exception as e:

            context = {'error': 'Failed to send email. Please try again later.'}
        else:
            ContactUs.objects.create(email=email, message=message, name=name)

        if context.get('error', None):
            # Render the template with success or error message
            return render(request, 'employee_contact.html', context)
        else:

            return render(request, 'employee_contact.html', context)


class LoginEmployee(View):
    def get(self, request):
        if request.user.is_authenticated:
            logout(request)
        return render(request, 'login_employee.html')

    def post(self, request):
        email = request.POST.get('email', "").strip()
        password = request.POST.get('password', "").strip()

        errors = {}

        if not email:
            errors['email'] = 'Please enter your email.'
        if not password:
            errors['password'] = 'Please enter your password.'

        if errors:
            return JsonResponse({'success': False, 'errors': errors}, status=400)

        try:
            user = RovieUser.objects.get(email=email)

        except RovieUser.DoesNotExist:
            return JsonResponse({'success': False, 'errors': {'email': 'This email does not exist.'}}, status=400)

        if user.is_deleted:
            return JsonResponse({'success': False, 'errors': {'email': 'This account does not exists.'}}, status=400)

        if not user.is_active:
            return JsonResponse({'success': False, 'errors': {'email': 'This account is deactivated by the admin.'}}, status=400)

        user = authenticate(request, email=email, password=password)

        if user is None or user.is_staff or user.is_superuser:
            return JsonResponse({'success': False, 'errors': {'password': 'Invalid  password.'}}, status=400)

        login(request, user)
        return JsonResponse({'success': True, 'redirect_url': '/new_employee_chat/'}, status=200)


class ForgotEmployee(View):

    def get(self, request):
        return render(request, 'forgot_employee.html')

    def post(self, request):
        email = request.POST.get("email", "").strip()
        errors = {}
        context = {}
        if not email.strip():
            errors["email"] = "Email is required"
        elif not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
            errors["email"] = "Invalid email address format."
        user = RovieUser.objects.filter(email=email).first()
        if not errors and not user:
            errors["email"] = "No user exists"
        if user and user.is_staff and user.is_superuser:
            errors["email"] = "No user exists"
        if not errors:
            otp = random.randint(1000, 9999)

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
            request.session['user_id'] = user.id
            user.otp = otp
            user.save()
            url = reverse('code_employee')
            request.session['email'] = email
            return redirect(f'{url}?email={email}')
        context["errors"] = errors
        context["email"] = email
        return render(request, "forgot_employee.html", context)


class CodeEmployee(View):

    def get(self, request):
        email = request.GET.get("email", "")
        return render(request, 'code_employee.html', context={"email": email})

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
            return render(request, "code_employee.html", context)
        otp = f"{otp1}{otp2}{otp3}{otp4}"
        user_otp = RovieUser.objects.filter(otp=otp, email=email)
        email = request.session.get('email')
        if user_otp:
            # context["message"] = ""
            return render(request, 'reset_employee.html', context)
        else:
            context["errors"] = errors
            errors["otp"] = "Please enter correct otp"
            return render(request, "code_employee.html", context)


# class CodeEmployee(View):

#     def get(self, request):
#         return render(request, 'code_employee.html')


class ResetEmployee(View):

    def get(self, request):
        return render(request, 'reset_employee.html')

    def post(self, request):
        password = request.POST.get("password", "").strip()
        email = request.POST.get("email", "").strip()
        confirm_password = request.POST.get("confirm_password", "").strip()
        errors = {}
        context = {}

        # Check if email exists and is valid
        if not email:
            errors["global"] = "Invalid request. Please try again."
        user = None
        if email:
            user = RovieUser.objects.filter(email=email).first()

            if not user:
                errors["global"] = "Invalid request. Please try again."

        # Check for password and confirm password fields
        if not password and not errors:
            errors["password"] = "New password is required"
        if not confirm_password and not errors.get("global", ""):
            errors["confirm_password"] = "Confirm password is required"

        # Password and confirm password matching check
        if password and confirm_password and password != confirm_password:
            errors["password"] = "Passwords do not match"

        # **Password Strength Validation** - Add this part for validation
        if password:
            if len(password) < 8 or not re.search(r'[A-Z]', password) or \
               not re.search(r'[a-z]', password) or not re.search(r'[0-9]', password) or \
               ' ' in password:
                errors['password'] = 'Password Should contain minimum 8 characters, Atleast One Uppercase letter , One lower Case letter , one special Character and one Digit'

        # # **Further Password Validation** (e.g. using Django’s built-in password validator)
        # if password and not errors:
        #     try:
        #         validate_password(password)  # This validates the password against Django's settings
        #     except ValidationError as e:
        #         errors['password'] = "Password should contain minimum 8 characters, one uppercase letter, one lowecase letter, one special character and digit"

        # If no errors, proceed with password change logic
        if not errors and user:
            old_password = user.password
            if user.check_password(password):
                errors["password"] = "Old & New Passwords cannot be the same. Please enter a different password."

            # If password is valid and not the same as old password
            if not errors:
                user.set_password(password)
                user.save()
                return redirect('login_employee')

        # If there are errors, return the form with error messages
        context["errors"] = errors
        context["password"] = password
        context["confirm_password"] = confirm_password
        context["email"] = email

        return render(request, "reset_employee.html", context)


class EmployeeLogout(View):

    def get(self, request):
        logout(request)
        storage = get_messages(request)

        return redirect("login_employee")


class EmployeeResendOtp(View):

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
        return render(request, 'code_employee.html', {'success': 'OTP sent successfully.', 'email': email})


class CustomAccountInactiveView(AccountInactiveView):
    '''
    view to inactive user
    '''

    def get(self, request, *args, **kwargs):
        messages.error(
            request, "Your account has been deactivated by the admin.")
        return redirect('login_employee')


class EmployeeRateThread(View):
    '''
    view to handle rating given by employee
    '''

    def get(self, request):
        '''
        get method to render to index page
        '''
        return render(request, 'new_employee_chat.html')

    def post(self, request):
        '''
        post method to save rating and handle room id
        '''

        rating_points = request.POST.get('rating')

        room_id = request.POST.get('room_id')

        try:
            get_room_id = ThreadModel.objects.get(id=room_id)
            if get_room_id.is_rating_done:
                return JsonResponse({"status": "error", "message": "Rating already done"}, status=400)
            if get_room_id:
                get_room_id.rating = rating_points
                get_room_id.is_rating_done = True
                get_room_id.rating_by = 'Employee'
                get_room_id.save()
        except ThreadModel.DoesNotExist:
            print(f"ThreadModel with ID {room_id} does not exist.")
        return redirect(f'/new_employee_chat/?room_id={room_id}')


class DeleteThread(View):
    '''
    views to delete thread
    '''

    def delete(self, request, id):
        '''
        view to delete particular thread
        '''
        user = request.user
        user.is_notification_read_employee = False
        user.save()
        user = RovieUser.objects.filter(
            is_staff=True, is_superuser=True).first()

        user.is_notification_read_admin = False
        user.save()

        get_thread = ThreadModel.objects.get(id=id)
        if get_thread:
            get_thread.is_deleted = True
            get_thread.deleted_at = now()
            get_thread.save()
        return JsonResponse({'message': 'Thread deleted successfully'}, status=200)


class NotificationIsReadOrNot(View):
    def get(self, request):
        get_all_deleted_Thread = ThreadModel.objects.filter(
            is_deleted=True, user=request.user).order_by('-deleted_at')
        notification = RovieUser.objects.get(email=request.user)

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
        return render(request, 'employee_notification.html', context)

    def post(self, request):
        notification = RovieUser.objects.get(email=request.user)

        get_all_deleted_Thread = ThreadModel.objects.filter(
            is_deleted=True, user=request.user).order_by('-deleted_at')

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

            notification.is_notification_read_employee = True
            notification.save()  # Save changes
            return render(request, 'employee_notification.html', context)
        return render(request, 'employee_notification.html', context)
