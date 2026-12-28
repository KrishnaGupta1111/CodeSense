import os

import requests

API_URL = "https://api.payments.example"


class PaymentFailed(Exception):
    pass


def call_api(path, data):
    headers = {"Authorization": "Bearer " + os.environ["PAYMENTS_KEY"]}
    response = requests.post(API_URL + path, json=data, headers=headers, timeout=10)
    if response.status_code != 200:
        raise PaymentFailed(response.text)
    return response.json()


def charge(card_token, amount_cents):
    # returns the payment id, raises PaymentFailed if the card is declined
    return call_api("/charges", {"card": card_token, "amount": amount_cents})["id"]


def refund(payment_id, amount_cents):
    call_api("/refunds", {"payment": payment_id, "amount": amount_cents})
