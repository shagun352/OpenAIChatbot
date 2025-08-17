# urls.py
from django.urls import path
from .views import *


urlpatterns = [

   path('index/', Home.as_view(), name='index'),
   path('forgot_employee/', ForgotEmployee.as_view(), name='forgot_employee'),
   path('code_employee/', CodeEmployee.as_view(), name='code_employee'),
   path('reset_employee/', ResetEmployee.as_view(), name='reset_employee'),
   path('', LoginEmployee.as_view(), name='login_employee'),
   path('employee_privacy/', EmployeePrivacy.as_view(), name='employee_privacy'),
   path('employee_terms/', EmployeeTerms.as_view(), name='employee_terms'),
   path('employee_contact/', EmployeeContact.as_view(), name='employee_contact'),
   path('employee_logout/', EmployeeLogout.as_view(), name='employee_logout'),
   path('resend_employee/',EmployeeResendOtp.as_view(),name='resend_employee'),
   path('accounts/inactive/', CustomAccountInactiveView.as_view(), name='account_inactive'),
   path('employee-rating',EmployeeRateThread.as_view(),name='employee_thread'),
   path('delete-thread/<uuid:id>/',DeleteThread.as_view(),name='delete_thread'),
   path('notification_read_or_not/',NotificationIsReadOrNot.as_view(),name='read_or_not'),
   path('new_employee_chat/',HomeChat.as_view(),name='new_employee_chat')

]