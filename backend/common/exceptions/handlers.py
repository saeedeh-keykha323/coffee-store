from rest_framework.views import exception_handler
from rest_framework.exceptions import ValidationError

def api_exception_handler(exc,context):
    response=exception_handler(exc,context)
    if response is None: return None
    details=response.data
    if isinstance(exc,ValidationError):
        response.data={'error':{'code':'validation_error','message':'اطلاعات ارسال‌شده معتبر نیست.','details':details}}
    else:
        code=getattr(exc,'default_code','request_error')
        message=details.get('detail',str(details)) if isinstance(details,dict) else str(details)
        response.data={'error':{'code':str(code),'message':str(message)}}
    return response
