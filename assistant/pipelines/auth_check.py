from integrations import gws, telegram
from integrations.gws import GWS_AUTH_EXPIRED

_ALERT = (
    "GWS token check FAILED (01:00 UTC)\n"
    "Newsletter pipeline will fail in 2 hours.\n\n"
    "Send #reauth for instructions."
)


def run() -> None:
    try:
        gws.cal_today()
    except RuntimeError as e:
        if GWS_AUTH_EXPIRED in str(e):
            telegram.send_message(_ALERT)
        else:
            raise
