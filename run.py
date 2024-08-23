import sys
import os.path
import time

sys.path.insert(0, '../okxconf')

from config import api_key, api_secret, passphrase, inst_type, spreadsheet_id
from okx import Account
from google_api import GoogleAPI

from datetime import datetime
from dateutil.relativedelta import relativedelta

# 初始化okx
okx = Account.AccountAPI(api_key, api_secret, passphrase, use_server_time=False, debug = False, flag='0')
googleAPI = GoogleAPI()

class Run_Main():

    # 字符串解析成数值类型
    def str_to_float(self, s, point):
        if s in (None, ""):
            return 0.0

        r = '{:.{}f}'.format(float(s), point)
        return float(r)

    # 获取查询okx 的偏移时间
    def get_query_time(self):

        last_sheet = googleAPI.get_last_sheet(spreadsheet_id)
        ## 没有历史数据
        if last_sheet == None:
            end = int(datetime.now().timestamp()) * 1000
            begin = int((datetime.now() - relativedelta(months=3)).timestamp())* 1000
            return [begin, end]

        # 只读取前两列
        sheet_name = last_sheet.get("properties", {}).get("title")
        sheet_name = f'{sheet_name}!A:B'
        sheet_values = googleAPI.get_sheet_values(spreadsheet_id, sheet_name)
        
        if sheet_values == None or len(sheet_values) <= 1:
            end = int(datetime.now().timestamp()) * 1000
            begin = int((datetime.now() - relativedelta(months=3)).timestamp())* 1000
            return [begin, end]
        
        # 按照更新时间排序
        sorted_data = sorted(sheet_values[1:], key=lambda x: x[1], reverse=True)
        if len(sorted_data[0][1] == 0):
            end = int(datetime.now().timestamp()) * 1000
            begin = int((datetime.now() - relativedelta(months=3)).timestamp())* 1000
            return [begin, end]

        ## 已经有历史数据了
        date_time = datetime.strptime(sorted_data[0][1], '%Y-%m-%d %H:%M:%S')
        begin = int(date_time.timestamp()) * 1000 + 1000
        end = int(begin) + 90 * 24 * 3600 * 1000
        now = int(datetime.now().timestamp()) * 1000
        if end > now: 
            end = now    
        
        return [begin, end]

    # 获取历史仓位信息
    def okx_get_positions_history(self, begin, end):
        
        print(datetime.now(), "okx 查询开始时间:", begin, " 结束时间:", end)    
        result = okx.get_positions_history(instType=inst_type, after=end,before=begin)

        if result == None or result["code"] != "0":
            print(datetime.now(), "okx 查询异常, 开始时间:", begin, ",结束时间:", end, ",查询结果:",result)    
            return None

        data = result['data']
        data = sorted(data, key=lambda x: x["uTime"], reverse=True)

        position_map = {}
        for item in data: 
            created_at = datetime.fromtimestamp(int(item["cTime"])/1000)
            updated_at = datetime.fromtimestamp(int(item["uTime"])/1000)
            sheet_name = created_at.strftime('%y%m')

            arr = position_map.get(sheet_name, None)
            if arr == None:
                arr = []

            arr.append([
                created_at.strftime('%Y-%m-%d %H:%M:%S'),
                updated_at.strftime('%Y-%m-%d %H:%M:%S'),
                self.str_to_float(item["openAvgPx"],2),
                self.str_to_float(item["closeAvgPx"],2),
                self.str_to_float(item["openMaxPos"],4),
                self.str_to_float(item["closeTotalPos"],4),
                self.str_to_float(item["realizedPnl"],2),
                self.str_to_float(item["fee"],2),
                self.str_to_float(item["fundingFee"],2),
                self.str_to_float(item["liqPenalty"],2),
                self.str_to_float(item["pnl"],2),
                self.str_to_float(item["pnlRatio"],2)])

            position_map[sheet_name] = arr

        return position_map

    # 更新表格数据
    def add_history_positions(self, position_map):

        if position_map != None and len(position_map) > 0:
            for key, value in position_map.items():
                rows = googleAPI.get_sheet_values(spreadsheet_id, key)
                
                if rows == None or len(rows) <= 1:
                    googleAPI.append_values_to_sheet(spreadsheet_id, key, value)
                    time.sleep(60) # 更新完，休眠60秒
                    self.update_formula(key, value) #更新公式
                else:
                    ## 合并历史数据和最新数据(排除header)
                    merged_values = self.merge_history_positions(rows[1:], value)
                    print(merged_values)
                    ## 从第二行开始更新表格
                    googleAPI.update_values_to_sheet(spreadsheet_id, key, merged_values, 2)
                    time.sleep(60)
                    self.update_formula(key, merged_values) #更新公式
        else:
            print(datetime.now(), "okx 数据为空")    
    
    def update_formula(self, sheet_name, rows):
        
        sheet_id = googleAPI.get_google_sheet_id(spreadsheet_id, sheet_name)

        requests = []
        for index, row in enumerate(rows):
            cell_range = f"M{index+2}"  # 公式将插入到 B 列
            formula = f'=Day(A{index+2})'  # 示例公式：将 A 列的值加上Day()这个函数
            requests.append({
                "repeatCell": {
                    "range": {
                        "sheetId": sheet_id,
                        "startRowIndex": index+1,  # 行号从 0 开始
                        "endRowIndex": index+2,
                        "startColumnIndex": 12,  # B 列的索引
                        "endColumnIndex": 13
                    },
                    "cell": {
                        "userEnteredValue": {
                            "formulaValue": formula
                        }
                    },
                    "fields": "userEnteredValue"
                }
            })
        googleAPI.update_formula(spreadsheet_id, sheet_name, requests)


    # 合并相同数据，保留新数据
    def merge_history_positions(self, sheet_values, positions):

        merged_dict = {}
        for item in sheet_values:
            merged_dict[item[0]] = [
            item[0],
            item[1],
            self.str_to_float(item[2],2),
            self.str_to_float(item[3],2),
            self.str_to_float(item[4],4),
            self.str_to_float(item[5],4),
            self.str_to_float(item[6],2),
            self.str_to_float(item[7],2),
            self.str_to_float(item[8],2),
            self.str_to_float(item[9],2),
            self.str_to_float(item[10],2),
            self.str_to_float(item[11],2)]
    

        for item in positions:
            merged_dict[item[0]] = item

        # 按照创建时间排序
        return sorted(merged_dict.values(), key=lambda x: x[1], reverse=True)

if __name__ == "__main__":
    print(datetime.now(), "开始执行")    
    instance = Run_Main()

    ## 读取okx 查询开始时间，结束时间
    begin, end = instance.get_query_time()
    print(datetime.now(), "开始时间:", begin, " 结束时间:",end)    
    ## 获取okx 历史仓位
    position_map = instance.okx_get_positions_history(begin,end)

    ## 更新历史仓位信息
    instance.add_history_positions(position_map)

    print(datetime.now(), "执行结束")    
        



