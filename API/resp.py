def format_resp(code, body, msg):
    if code == 0:
        code = 200
    elif code == -1:
        code = 400
    else:
        code = code
    resp = {
        "code": code,
        "data": body,
        "message": msg
    }
    return resp
