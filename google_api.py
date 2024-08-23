import os.path
import time
import re
import sys

sys.path.insert(0, '../okxconf')

from datetime import datetime

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config import inst_type, scopes, credentials_file,authorized_user_file

header = [["cTime\n(仓位创建时间)","uTime\n仓位更新时间","openAvgPx\n开仓均价","closeAvgPx\n平仓均价","openMaxPos\n最大持仓量","closeTotalPos\n累计平仓量","realizedPnl\n已实现收益","fee\n累计手续费金额","fundingFee\n累计资金费用","liqPenalty\n累计爆仓罚金","pnl\n平仓收益额","pnlRatio\n平仓收益率", "Day"]]

class GoogleAPI(object):

    def __init__(self):
        self.service = self.init_google_service()

    def init_google_service(self):
    
        # google docs 授权信息
        creds = None
        if os.path.exists(authorized_user_file):
            creds = Credentials.from_authorized_user_file(authorized_user_file, scopes)
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(credentials_file, scopes)
                creds = flow.run_local_server(port=0)
            with open(authorized_user_file, "w") as token:
                token.write(creds.to_json())

        # 初始化google docs service
        service = build('sheets', 'v4', credentials=creds)
        return service

    # 获取文档的最后一个sheet
    def get_last_sheet(self, spreadsheet_id):
        spreadsheet = self.service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
        sheets = spreadsheet.get('sheets', [])

        # 正则表达式
        pattern = r'^\d{2}(0[1-9]|1[0-2])$'
        
        sheet_arr = []
        for sheet in sheets:
            sheet_name = sheet.get("properties", {}).get("title")
            if not re.match(pattern, sheet_name):
                sheets.remove(sheet)

        if len(sheets) == 0:
            return None

        sheets.sort(key=lambda x: x['properties']['title'])

        return sheets[-1]

    def add_header(self, spreadsheet_id, sheet_name):
        print(datetime.now(), "add_header:", sheet_name)    
        self.service.spreadsheets().values().append(
            spreadsheetId=spreadsheet_id,
            range=f'{sheet_name}!A1',
            valueInputOption="RAW",
            body={
                "values": header
            }
        ).execute()
        time.sleep(20)

    def create_sheet(self, spreadsheet_id, sheet_name):
        print(datetime.now(), "create_sheet:", sheet_name)    
        requests = [{
            'addSheet': {
                'properties': {
                    'title': sheet_name
                }
            }
        }]
        body = {
            'requests': requests
        }
        response = self.service.spreadsheets().batchUpdate(
            spreadsheetId=spreadsheet_id,
            body=body
        ).execute()
        time.sleep(20)
        return response
    
        # append 数据
    def update_values_to_sheet(self,spreadsheet_id, sheet_name, values, pos):

        if len(values) == 0:
            return " update_values_to_sheet values is empty"
        
        range_name = f'{sheet_name}!A{pos}'
        # 追加数据
        self.service.spreadsheets().values().update(
            spreadsheetId=spreadsheet_id,
            range=range_name,
            valueInputOption="RAW",
            body={
                "values": values
            }
        ).execute()

    def update_formula(self, spreadsheet_id, sheet_name, requests):
        
        batch_update_request = {
            'requests': requests
        }

        self.service.spreadsheets().batchUpdate(
            spreadsheetId=spreadsheet_id,
            body=batch_update_request
        ).execute()

    # append 数据
    def append_values_to_sheet(self,spreadsheet_id, sheet_name, values):

        if len(values) == 0:
            return " append_values_to_sheet values is empty"
        
        sheet_id = self.get_sheet_id_by_name(spreadsheet_id, sheet_name)
        # 如果sheet不存在，创建一个
        if sheet_id is None:
            self.create_sheet(spreadsheet_id,sheet_name)
            self.add_header(spreadsheet_id, sheet_name)
        
        # 追加数据
        self.service.spreadsheets().values().append(
            spreadsheetId=spreadsheet_id,
            range=f'{sheet_name}!A1',
            valueInputOption="RAW",
            body={
                "values": values
            }
        ).execute()

    # 读取sheet数据
    def get_sheet_values(self,spreadsheet_id, range_name):

        sheet_id = self.get_sheet_id_by_name(spreadsheet_id, range_name)
        if sheet_id is None:
            return None

        result = self.service.spreadsheets().values().get(spreadsheetId=spreadsheet_id, range=range_name).execute()
        rows = result.get('values', [])
        return rows

    def get_google_sheet_id(self, spreadsheet_id, range_name):
        sheet_metadata = self.service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
        sheet_id = None

        for sheet in sheet_metadata['sheets']:
            if sheet['properties']['title'] == range_name:
                sheet_id = sheet['properties']['sheetId']
                break

        return sheet_id

    # 获取sheet 最后一行
    def get_last_row(self,spreadsheet_id, range_name):

        sheet_id = self.get_sheet_id_by_name(spreadsheet_id, range_name)
        if sheet_id is None:
            return [None, 0]

        result = self.service.spreadsheets().values().get(spreadsheetId=spreadsheet_id, range=range_name).execute()
        rows = result.get('values', [])
        if len(rows) <= 1:
            return [None, 0]
        
        for index, value in enumerate(reversed(rows)):
            if not self.is_row_empty(value):
                #列索引从1开始，不需要减1了
                pos = len(rows) -index 
                return [value, pos]
    
    def get_sheet_id_by_name(self, spreadsheet_id, sheet_name):
        spreadsheet = self.service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
        sheets = spreadsheet.get('sheets', [])
        
        for sheet in sheets:
            if sheet.get("properties", {}).get("title") == sheet_name:
                return sheet.get("properties", {}).get("sheetId")
        return None
    
    def is_row_empty(self, row):
        if not row:  # 如果行完全为空
            return True
        if all(cell == '' for cell in row):  # 如果行中的每个单元格都是空字符串
            return True
        return False
