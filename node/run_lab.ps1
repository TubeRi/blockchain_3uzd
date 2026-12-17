param(
    [string]$BitcoinBin = '',
    [string]$Python = 'python',
    [string]$Merkle = '',
    [switch]$NodeOnly,
    [string]$LabDir = (Join-Path $HOME ('bitcoin-regtest-a3-' + (Get-Date -Format 'yyyyMMdd-HHmmss')))
)

$ErrorActionPreference = 'Stop'
if (Test-Path -LiteralPath $LabDir) {
    throw "Choose a new lab directory. This demo expects an empty chain: $LabDir"
}
$root = Split-Path -Parent $PSScriptRoot
$bitcoind = 'bitcoind'
$cli = 'bitcoin-cli'
if ($BitcoinBin) {
    $bitcoind = Join-Path $BitcoinBin 'bitcoind.exe'
    $cli = Join-Path $BitcoinBin 'bitcoin-cli.exe'
}
$bitcoind = (Get-Command $bitcoind -CommandType Application).Source
$cli = (Get-Command $cli -CommandType Application).Source
$LabDir = (New-Item -ItemType Directory -Path $LabDir).FullName
$run = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$evidence = (New-Item -ItemType Directory -Force -Path (Join-Path $PSScriptRoot "evidence/$run")).FullName

function Invoke-Rpc {
    $result = & $cli -regtest "-datadir=$LabDir" -rpcport=18443 -rpcclienttimeout=30 @args
    if ($LASTEXITCODE -ne 0) { throw "bitcoin-cli failed: $($args -join ' ')" }
    $result
}

function Save-Evidence($Name, $Lines) {
    $Lines | Set-Content -LiteralPath (Join-Path $evidence $Name) -Encoding utf8
}

function Invoke-Analysis($OutputName, $ScriptName) {
    $scriptPath = Join-Path (Join-Path $root 'python') $ScriptName
    $result = & $Python $scriptPath @args
    if ($LASTEXITCODE -ne 0) { throw "Python analysis failed: $ScriptName" }
    Save-Evidence $OutputName $result
    $result | Write-Host
}

$oldLabDir = $env:LAB_DIR
$oldPort = $env:LAB_RPC_PORT
$env:LAB_DIR = $LabDir
$env:LAB_RPC_PORT = '18443'
$process = $null
try {
    Save-Evidence '00_versions.txt' @((Get-Date).ToUniversalTime().ToString('o'); & $bitcoind "-datadir=$LabDir" -nosettings --version; & $cli --version)
    $process = Start-Process -FilePath $bitcoind -ArgumentList "-regtest -datadir=`"$LabDir`" -rpcport=18443 -port=18444 -server -printtoconsole=0" -WindowStyle Hidden -PassThru
    $cookie = Join-Path $LabDir 'regtest/.cookie'
    $deadline = (Get-Date).AddSeconds(30)
    while (-not (Test-Path -LiteralPath $cookie)) {
        if ($process.HasExited -or (Get-Date) -ge $deadline) {
            throw "Bitcoin Core did not create its RPC cookie. See $LabDir/regtest/debug.log."
        }
        Start-Sleep -Milliseconds 200
    }
    $initial = Invoke-Rpc -rpcwait -rpcwaittimeout=30 getblockchaininfo
    Save-Evidence '01_chain.json' $initial
    Save-Evidence '01_network.json' (Invoke-Rpc getnetworkinfo)
    Save-Evidence '01_peers.txt' (Invoke-Rpc getconnectioncount)
    Save-Evidence '01_observed.txt' (Get-Date).ToUniversalTime().ToString('o')
    if (($initial | ConvertFrom-Json).chain -ne 'regtest' -or ($initial | ConvertFrom-Json).blocks -ne 0) {
        throw 'Expected a fresh regtest node.'
    }

    Invoke-Rpc -named createwallet wallet_name=MIF load_on_startup=true | Out-Null
    Invoke-Rpc -named createwallet wallet_name=student load_on_startup=true | Out-Null
    $miner = Invoke-Rpc -rpcwallet=MIF getnewaddress mining bech32
    $recipient = Invoke-Rpc -rpcwallet=student getnewaddress payment bech32
    Invoke-Rpc generatetoaddress 101 $miner | Out-Null
    Save-Evidence '02_balances.json' (Invoke-Rpc -rpcwallet=MIF getbalances)
    Save-Evidence '03_prevouts.json' (Invoke-Rpc -rpcwallet=MIF listunspent)

    $txid = Invoke-Rpc -rpcwallet=MIF -named sendtoaddress "address=$recipient" amount=1 fee_rate=2
    # Wait for the recipient wallet to process the node's mempool notification.
    Invoke-Rpc syncwithvalidationinterfacequeue | Out-Null
    $before = Invoke-Rpc -rpcwallet=student gettransaction $txid
    Save-Evidence '04_before_wallet.json' $before
    Save-Evidence '04_before_mempool.json' (Invoke-Rpc getmempoolinfo)
    Save-Evidence '04_mempool_entry.json' (Invoke-Rpc getmempoolentry $txid)
    if (($before | ConvertFrom-Json).confirmations -ne 0) { throw 'Expected zero confirmations.' }

    Invoke-Rpc generatetoaddress 1 $miner | Out-Null
    $block = Invoke-Rpc getbestblockhash
    $after = Invoke-Rpc -rpcwallet=student gettransaction $txid
    Save-Evidence '05_after_wallet.json' $after
    Save-Evidence '05_sender_wallet.json' (Invoke-Rpc -rpcwallet=MIF gettransaction $txid)
    Save-Evidence '05_after_mempool.json' (Invoke-Rpc getmempoolinfo)
    if (($after | ConvertFrom-Json).confirmations -lt 1) { throw 'Expected at least one confirmation.' }
    $raw = Invoke-Rpc getrawtransaction $txid 0 $block
    Save-Evidence '06_payment.hex' $raw
    Save-Evidence '06_decoded_payment.json' (Invoke-Rpc decoderawtransaction $raw)
    $blockJson = Invoke-Rpc getblock $block
    Save-Evidence '06_block.json' $blockJson
    Save-Evidence '06_block_header.json' (Invoke-Rpc getblockheader $block)
    Save-Evidence '06_block_header.hex' (Invoke-Rpc getblockheader $block false)
    Save-Evidence '06_ids.txt' @("txid=$txid", "blockhash=$block", "recipient=$recipient")

    if ($Merkle) {
        $blockInfo = $blockJson | ConvertFrom-Json
        $leaves = $blockInfo.tx
        $computed = & $Merkle @leaves
        if ($LASTEXITCODE -ne 0 -or $computed -ne $blockInfo.merkleroot) { throw 'Regtest Merkle roots differ.' }
        Save-Evidence '07_merkle.txt' @("Block: $block", "Computed: $computed", "RPC: $($blockInfo.merkleroot)")
    }

    if (-not $NodeOnly) {
        Save-Evidence '00_python_version.txt' (& $Python --version)
        Invoke-Analysis '08_node.txt' 'rpc_example.py'
        Invoke-Analysis '09_transaction.txt' 'rpc_transaction.py' $txid $block --recipient $recipient --prevouts (Join-Path $evidence '03_prevouts.json')
        Invoke-Analysis '10_block.txt' 'rpc_block.py' $block
    }
    Write-Host "Evidence: $evidence"
} finally {
    if ($process -and -not $process.HasExited) {
        if (Test-Path -LiteralPath (Join-Path $LabDir 'regtest/.cookie')) {
            & $cli -regtest "-datadir=$LabDir" -rpcport=18443 -rpcclienttimeout=10 stop | Out-Null
            if ($LASTEXITCODE -eq 0) { [void]$process.WaitForExit(10000) }
        }
        if (-not $process.HasExited) { Write-Warning "Lab node is still running in $LabDir." }
    }
    $env:LAB_DIR = $oldLabDir
    $env:LAB_RPC_PORT = $oldPort
}
