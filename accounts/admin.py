from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import accountsAddressModel, accountsUserFitDetailsModel, accountsUserModel, accountsUserProfileModel,accountsPhoneOTPModel,accountsEmailOTPModel,accountsPasswordResetOTPModel,accountsUserReferalCodeModel

admin.site.register(accountsUserModel, UserAdmin)
admin.site.register(accountsAddressModel)
admin.site.register(accountsUserFitDetailsModel)
admin.site.register(accountsUserProfileModel)
admin.site.register(accountsPhoneOTPModel)
admin.site.register(accountsEmailOTPModel)
admin.site.register(accountsPasswordResetOTPModel)
admin.site.register(accountsUserReferalCodeModel)