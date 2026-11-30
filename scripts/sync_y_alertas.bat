@echo off
:: sync_y_alertas.bat - la corrida diaria: la tarea WurthAlertas lo corre a las 08:00, en la sesion del usuario.
::   [1/6] tareas_propias.py --avisar  que las tareas de alerta sigan siendo suyas (si no, mail a Sistemas)
::   [2/6] sincronizar_informix.py     ventas, plan, cartera y fechas de los vendedores desde MSPA. Si falla,
::                                     corta aca: sin eso no hay nada nuevo que puntuar
::   [3/6] sincronizar_reactor.py      visitas, llamadas, acompanamiento y ausencias desde Reactor
::   [4/6] sincronizar_sundb.py        la cobranza desde SUN
::   [5/6] snapshot_mensual.py         el puntaje del mes anterior, en score_historico
::   [6/6] enviar_alertas.py           el mail con los vendedores criticos
:: Lo que muestra cada paso queda en data\sync_y_alertas.log, y el de la corrida anterior en
:: data\sync_y_alertas_anterior.log: corre sin nadie mirando y la ventana se cierra al terminar.
:: Sale con 0 si anduvo todo, con 1 si fallo MSPA (no corrio nada mas) y con 2 si termino pero fallo algun
:: paso: es el "Resultado de la ultima ejecucion" de WurthAlertas en el Programador de tareas.
setlocal
CALL "%~dp0python_paths.bat"
cd /d C:\alerta-de-fluctuacion

:: Los scripts imprimen caracteres (flechas, lineas) que no entran en el cp1252 con que Python escribe en un
:: archivo: sin esto, con la salida en el registro, fallarian. Sin buffer, un error queda en el orden en que paso.
set "PYTHONIOENCODING=utf-8"
set "PYTHONUNBUFFERED=1"
set "LOG=C:\alerta-de-fluctuacion\data\sync_y_alertas.log"
set "FALLO="
if not exist data\ mkdir data
if exist "%LOG%" move /y "%LOG%" "C:\alerta-de-fluctuacion\data\sync_y_alertas_anterior.log" >NUL 2>&1
:: Si el registro no se puede escribir, la corrida sigue igual, sin registro: nunca se frena por eso.
2>NUL (
    >>"%LOG%" (call )
) || set "LOG=NUL"
call :anotar "Empieza la corrida diaria."

call :anotar "[1/6] Revisando que las tareas de alerta sigan siendo suyas..."
%PY64% scripts\tareas_propias.py --avisar >>"%LOG%" 2>&1
if errorlevel 1 (
    set "FALLO=1"
    call :anotar "AVISO: una tarea de alerta cambio, no esta o no se pudo leer. Sigo con el resto."
)

call :anotar "[2/6] Sincronizando Informix..."
%PY32% scripts\sincronizar_informix.py >>"%LOG%" 2>&1
if errorlevel 1 (
    call :anotar "ERROR en la sincronizacion de Informix. Corto aca: no corre ningun paso mas."
    echo El detalle quedo en %LOG%
    exit /b 1
)

call :anotar "[3/6] Sincronizando Reactor CRM (actividad, ausencias, acompanamiento)..."
%PY32% scripts\sincronizar_reactor.py >>"%LOG%" 2>&1
if errorlevel 1 (
    set "FALLO=1"
    call :anotar "AVISO: fallo el sync de Reactor. Sigo con el resto."
)

call :anotar "[4/6] Sincronizando SUNDB (cobranza real)..."
%PY32% scripts\sincronizar_sundb.py >>"%LOG%" 2>&1
if errorlevel 1 (
    set "FALLO=1"
    call :anotar "AVISO: fallo el sync de SUNDB. Sigo con el resto."
)

call :anotar "[5/6] Guardando snapshot de scores del mes..."
%PY64% scripts\snapshot_mensual.py >>"%LOG%" 2>&1
if errorlevel 1 (
    set "FALLO=1"
    call :anotar "AVISO: fallo el snapshot de scores. Sigo con el resto."
)

call :anotar "[6/6] Verificando alertas email..."
%PY64% scripts\enviar_alertas.py >>"%LOG%" 2>&1
if errorlevel 1 (
    set "FALLO=1"
    call :anotar "AVISO: fallaron las alertas por mail. La proxima corrida las vuelve a intentar."
)

if defined FALLO (
    call :anotar "Termino, pero fallo algun paso: ver los AVISO de este registro."
    echo El detalle quedo en %LOG%
    exit /b 2
)
call :anotar "Proceso completo."
echo El detalle quedo en %LOG%
exit /b 0

:: Lo muestra en la ventana y lo anota en el registro, con la fecha y la hora.
:anotar
echo %~1
>>"%LOG%" echo %date% %time:~0,8% %~1
exit /b 0
