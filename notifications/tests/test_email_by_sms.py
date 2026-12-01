import copy
import importlib.util
import io
import json
import os
from pathlib import Path
import unittest
from botocore.exceptions import ClientError, ReadTimeoutError

os.environ.update(REQUEST_TABLE='test', AWS_DEFAULT_REGION='us-west-2', AWS_ACCESS_KEY_ID='testing', AWS_SECRET_ACCESS_KEY='testing',
                  INSTANCE_ID='6c3a3817-e13f-5d50-bacb-4852090ef19e', COLLECTOR_FLOW_ID='collector', CONNECT_PHONE_ARN='arn:aws:connect:us-west-2:123456789012:phone-number/existing',
                  NOTIFICATION_FUNCTION_ARN='arn:aws:lambda:us-west-2:123456789012:function:NeptuneNotificationService', AWS_EC2_METADATA_DISABLED='true')
spec=importlib.util.spec_from_file_location('runtime',Path(__file__).parent.parent/'lambda/email_by_sms.py')
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
ID='326d62ad-3591-559c-991b-caf79235a2f3'
PHONE='+12125550123'

def condition_error():
    return ClientError({'Error':{'Code':'ConditionalCheckFailedException','Message':'not eligible'}},'UpdateItem')

class Table:
    def __init__(self):self.data={}
    def get_item(self,Key,**kwargs):return {'Item':copy.deepcopy(self.data[Key['pk']])} if Key['pk'] in self.data else {}
    def put_item(self,Item,**kwargs):
        if Item['pk'] in self.data:raise condition_error()
        self.data[Item['pk']]=copy.deepcopy(Item)
    def update_item(self,Key,UpdateExpression,ExpressionAttributeValues,ExpressionAttributeNames=None,ConditionExpression=None):
        item=self.data[Key['pk']];v=ExpressionAttributeValues
        if ConditionExpression and '#s' in ConditionExpression:
            allowed={v[k] for k in (':starting',':waiting') if k in v}
            if item['status'] not in allowed:raise condition_error()
            if ':now' in v and item['expiresAt']<=v[':now']:raise condition_error()
        if ':contact' in v:item.update(smsContactId=v[':contact'],status=v[':waiting'])
        if ':processing' in v:item.update(status=v[':processing'],emailHash=v[':hash'])
        if ':s' in v:item.update(status=v[':s'],messageId=v[':message'])
        if ':cancelled' in v:item['status']=v[':cancelled']
        return {}

class Connect:
    def __init__(self):self.calls=[]
    def start_outbound_chat_contact(self,**kwargs):self.calls.append(kwargs);return {'ContactId':'sms-contact'}

class Sender:
    def __init__(self):self.calls=[];self.result={'resultCode':'ACCEPTED','messageId':'email-message'};self.error=None
    def invoke(self,**kwargs):
        self.calls.append(kwargs)
        if self.error:raise self.error
        return {'Payload':io.BytesIO(json.dumps(self.result).encode())}

class Tests(unittest.TestCase):
    def setUp(self):r.table=Table();r.connect=Connect();r.lam=Sender()
    def begin(self,consent='true',number=PHONE):
        return r.lambda_handler({'Details':{'ContactData':{'ContactId':ID},'Parameters':{'phone':number,'consent':consent}}},None)
    def event(self,email,attrs=None):
        return {'inputTranscript':email,'sessionState':{'intent':{'name':'FallbackIntent','state':'ReadyForFulfillment'},
            'sessionAttributes':attrs or {'neptuneEmailRequestId':ID,'neptuneCustomerPhone':PHONE}}}
    def send(self,email,attrs=None):return r.lambda_handler(self.event(email,attrs),None)
    def test_no_consent_and_bad_phone_do_not_create_contact(self):
        self.assertEqual(self.begin(consent='false')['resultCode'],'CONSENT_REQUIRED')
        self.assertEqual(self.begin(number='123')['resultCode'],'INVALID_PHONE')
        self.assertEqual(r.table.data,{})
        self.assertEqual(r.connect.calls,[])
        self.assertEqual(r.lam.calls,[])
    def test_repeat_request_does_not_create_second_sms_contact(self):
        self.assertEqual(self.begin()['resultCode'],'EMAIL_REQUESTED')
        self.assertEqual(self.begin()['resultCode'],'EMAIL_REQUESTED')
        self.assertEqual(len(r.connect.calls),1)
        self.assertEqual(r.connect.calls[0]['SourceEndpoint']['Type'],'CONNECT_PHONENUMBER_ARN')
    def test_literal_typed_address_and_repeat_fulfillment(self):
        self.begin();out=self.send('customer@example.test')
        self.assertEqual(out['sessionState']['dialogAction']['type'],'Close')
        payload=json.loads(r.lam.calls[0]['Payload'])
        self.assertEqual(payload['Details']['Parameters']['email'],'customer@example.test')
        self.assertEqual(payload['Details']['Parameters']['consent'],'true')
        self.send('customer@example.test')
        self.assertEqual(len(r.lam.calls),1)
        self.assertEqual(r.table.data[ID]['status'],'SUBMITTED')
        self.assertNotIn('email',r.table.data[ID])
    def test_missing_at_reasks_without_sending(self):
        self.begin();out=self.send('customer.example.test')
        self.assertEqual(out['sessionState']['dialogAction'],{'type':'ElicitIntent'})
        self.assertNotIn('intent',out['sessionState'])
        self.assertEqual(r.lam.calls,[])
        self.assertEqual(r.table.data[ID]['status'],'WAITING')
        self.send('customer@example.test',out['sessionState']['sessionAttributes'])
        self.assertEqual(len(r.lam.calls),1)
    def test_partial_lex_slot_does_not_replace_literal_text(self):
        self.begin()
        event=self.event('customer@example.test')
        event['sessionState']['intent']={'name':'CollectEmail','state':'ReadyForFulfillment',
            'slots':{'Email':{'value':{'originalValue':'@example.test','resolvedValues':[]}}}}
        r.lambda_handler(event,None)
        self.assertEqual(json.loads(r.lam.calls[0]['Payload'])['Details']['Parameters']['email'],'customer@example.test')
    def test_three_invalid_replies_stop_without_sending(self):
        self.begin();attrs=None
        for index in range(3):
            out=self.send('missing-at.example.com',attrs)
            attrs=out['sessionState']['sessionAttributes']
            self.assertEqual(attrs['neptuneEmailAttempts'],str(index+1))
        self.assertEqual(out['sessionState']['intent']['state'],'Failed')
        self.assertEqual(r.lam.calls,[])
    def test_other_phone_expiry_and_no_request_cannot_send(self):
        self.begin()
        self.send('customer@example.test',{'neptuneEmailRequestId':ID,'neptuneCustomerPhone':'+12125550124'})
        r.table.data[ID]['expiresAt']=0
        self.send('customer@example.test')
        self.assertEqual(r.lam.calls,[])
        self.assertEqual(r.lambda_handler(self.event('a@example.com',{'neptuneCustomerPhone':PHONE}),None)['sessionState']['intent']['state'],'Failed')
    def test_timeout_never_automatically_resends(self):
        self.begin();r.lam.error=ReadTimeoutError(endpoint_url='https://lambda.us-west-2.amazonaws.com')
        self.send('customer@example.test');self.send('customer@example.test')
        self.assertEqual(len(r.lam.calls),1)
        self.assertEqual(r.table.data[ID]['status'],'PROCESSING')
    def test_cancel_stops_request(self):
        self.begin();self.send('cancel');self.send('customer@example.test')
        self.assertEqual(r.lam.calls,[])
        self.assertEqual(r.table.data[ID]['status'],'CANCELLED')
    def test_provider_failure_is_not_success(self):
        self.begin();r.lam.result={'resultCode':'FAILED','errorCode':'AccessDeniedException'}
        result=self.send('customer@example.test')
        self.assertEqual(result['sessionState']['intent']['state'],'Failed')
        self.assertEqual(r.table.data[ID]['status'],'FAILED')

if __name__=='__main__':unittest.main(verbosity=2)
