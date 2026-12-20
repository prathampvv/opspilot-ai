MAX_ATTEMPTS=3

def retry_delay(attempt,code):
    if code in (502,503,504) and 1<=attempt<MAX_ATTEMPTS:
        return 10*attempt
    return None
