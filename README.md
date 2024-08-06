# cexperp2excel

# reference
- https://www.youtube.com/watch?v=YF7Ad-7pvks

# 1.Install

    sudo pip3 install -r requirements.txt

# 2.Update config(./config.py)

## a. create okx conf directory & add config files into it
    mkdir ~/okxconf
    cp ./okxconf/config.py.template ~/okxconf/config.py

## b. update config file with the actual value
### okx config
    api_key = '******'
    api_secret = '*****'
    passphrase = '*****'
    inst_type = 'SWAP'
    inst_id_list = `['ETH-USDT']`

### google docs config
    1. google docs 授权信息（需要在开启google sheet api权限，并完成授权）
    scopes = `['https://www.googleapis.com/auth/spreadsheets']`
    credentials_file = 'credentials.json'
    authorized_user_file = 'token.json'

    2. 目标表格 ID 和范围
    spreadsheet_id = '*****'
    range_name = 'Sheet1'

# 3. Get Google credential
## a. Go to Google cloud dashboard to get credentials for Spreadsheet API
## b. run python to get Google activation link $L1
    cd ~/cexperp2excel && python ./run.py
    
## c. load the above Google activation link from web browser & get another localhost link $L2 and run it with the same Linux shell as above
    curl $L2
    
## d. aftre step-b, `google.token.json` will be created in the okxconf folder

# 4.Add a cron job
    0 * * * *  python  ~/cexperp2excel/run.py &> /tmp/run.log 2>&1 &
