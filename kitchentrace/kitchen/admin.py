from django.contrib import admin

from kitchentrace.kitchen.models import Location, Supplier

admin.site.register([Supplier, Location])
