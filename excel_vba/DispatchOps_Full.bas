Option Explicit

' DispatchOps Pivot & Gantt Edition - native Excel VBA, Mac and Windows.
' Creates ONLY the Dispatch_Pivot sheet containing:
'   - 6 PivotTables (B:M and O:P)
'   - 5 visible, formula-linked Helper Tables ("ban phu") (R:W)
'   - Multi-Trip Gantt Matrix (R35:Z<last>) + Stacked Bar Gantt Chart (AB6:AN36)
' Does NOT create Dispatch_Board or touch any source worksheet.
Private Const PS As String = "Dispatch_Pivot"
Private Const RS As String = "route_data"
Private Const OS As String = "ga_routes_excel_ready"
Private Const SEAL As String = "DispatchOps/v1"
Private Const FACE As String = "Arial"
Private Const MONEY As String = "#,##0"
Private Const PCT As String = "0.0%"
Private Const DEC2 As String = "#,##0.00"
Private Const TR_M As String = "0.00"
Private Const STYLE_NAME As String = "DispatchTeal"
Private Const SLICER_PREFIX As String = "slc_Dispatch_"

Private stepName As String

Public Sub BuildPivots()
    BuildPivotWorkbook
End Sub

' Backward-compatible alias
Public Sub BuildDispatch()
    BuildPivotWorkbook
End Sub

' Decode BMP ~XXXX escapes so the .bas file stays pure ASCII on Mac & Windows.
Private Function T(ByVal s As String) As String
    Dim i As Long
    i = InStr(s, "~")
    Do While i > 0
        s = Left$(s, i - 1) & ChrW$(CLng("&H" & Mid$(s, i + 1, 4))) & Mid$(s, i + 5)
        i = InStr(i + 1, s, "~")
    Loop
    T = s
End Function

Private Function FetchSheet(ByVal key As String) As Worksheet
    On Error Resume Next
    Set FetchSheet = ThisWorkbook.Worksheets(key)
    On Error GoTo 0
End Function

Private Sub CheckOps(ByVal ok As Boolean, ByVal reason As String)
    If Not ok Then Err.Raise vbObjectError + 715, "DispatchOps", reason
End Sub

Private Sub CheckOwner(ByVal sh As Worksheet)
    If sh Is Nothing Then Exit Sub
    CheckOps (CStr(sh.Range("A1").Value2) = SEAL), T("T~00EAn sheet ~0111~00E3 d~00F9ng. H~00E3y ~0111~1ED5i t~00EAn sheet n~00E0y tr~01B0~1EDBc khi t~1EA1o b~00E1o c~00E1o. ") & sh.Name
End Sub

Private Function GetSource(ByVal shName As String, ByVal fields As String) As Variant
    Dim sh As Worksheet, tb As ListObject, src As Variant, a() As Variant
    Dim f As Variant, i As Long, k As Long, j As Long, col As Long
    Set sh = FetchSheet(shName)
    CheckOps Not sh Is Nothing, T("Thi~1EBFu sheet ") & shName
    CheckOps sh.ListObjects.Count > 0, T("Thi~1EBFu b~1EA3ng d~1EEF li~1EC7u tr~00EAn ") & shName
    Set tb = sh.ListObjects(1)
    CheckOps tb.ListRows.Count > 0, T("B~1EA3ng ch~01B0a c~00F3 d~1EEF li~1EC7u tr~00EAn ") & shName
    src = tb.DataBodyRange.Value2
    f = Split(fields, "|")
    ReDim a(1 To UBound(src, 1), 1 To UBound(f) + 1)
    For j = 0 To UBound(f)
        col = 0
        For k = 1 To tb.ListColumns.Count
            If StrComp(Trim$(tb.ListColumns(k).Name), CStr(f(j)), vbTextCompare) = 0 Then col = k
        Next k
        CheckOps col > 0, shName & " - " & T("thi~1EBFu c~1ED9t ") & f(j)
        For i = 1 To UBound(src, 1)
            If IsError(src(i, col)) Then Err.Raise vbObjectError + 716, , shName & " / " & f(j) & " / " & (i + 1)
            CheckOps Len(Trim$(CStr(src(i, col)))) > 0, shName & " / " & f(j) & T(" tr~1ED1ng t~1EA1i d~00F2ng ") & (i + 1)
            a(i, j + 1) = src(i, col)
        Next i
    Next j
    GetSource = a
End Function

Private Function ItemIndex(ByVal entries As Collection, ByVal key As String) As Long
    On Error Resume Next
    ItemIndex = CLng(entries.Item("k" & key))
    On Error GoTo 0
End Function

Private Function Readable(ByVal s As String) As String
    Select Case s
        Case "Noi_Do": Readable = T("N~1ED9i ~0111~00F4")
        Case "Ngoai_Thanh": Readable = T("Ngo~1EA1i th~00E0nh")
        Case "Cargo_Van": Readable = "Van"
        Case "14ft_Box_Truck": Readable = T("Xe t~1EA3i 14 ft")
        Case "24ft_Box_Truck": Readable = T("Xe t~1EA3i 24 ft")
        Case "Binh_Tan": Readable = T("B~00ECnh T~00E2n")
        Case "Tan_Binh": Readable = T("T~00E2n B~00ECnh")
        Case "Binh_Chanh": Readable = T("B~00ECnh Ch~00E1nh")
        Case "Binh_Thanh": Readable = T("B~00ECnh Th~1EA1nh")
        Case "Phu_Nhuan": Readable = T("Ph~00FA Nhu~1EADn")
        Case "TP_Thu_Duc": Readable = T("TP Th~1EE7 ~0110~1EE9c")
        Case "Hoc_Mon": Readable = T("H~00F3c M~00F4n")
        Case Else: Readable = Replace(Replace(s, "Quan_", T("Qu~1EADn ")), "_", " ")
    End Select
End Function

Private Function ShiftLabel(ByVal s As String) As String
    Select Case s
        Case T("Ca S~00E1ng"): ShiftLabel = T("1. S~00E1ng")
        Case T("Ca Chi~1EC1u"): ShiftLabel = T("2. Chi~1EC1u")
        Case T("Ca T~1ED1i"): ShiftLabel = T("3. T~1ED1i")
        Case Else: ShiftLabel = s
    End Select
End Function

Private Function KeyOf(ByRef x As Variant, ByVal i As Long) As String
    KeyOf = Trim$(CStr(x(i, 1))) & "/" & Trim$(CStr(x(i, 3)))
End Function

Private Function ToHours(ByVal rawVal As Variant, ByVal ctx As String) As Double
    Dim dVal As Double, s As String, parts As Variant
    Dim hh As Double, mm As Double, ss As Double
    If IsNumeric(rawVal) Then
        dVal = CDbl(rawVal)
        If dVal >= 0 And dVal <= 1.5 Then
            ToHours = dVal * 24
        Else
            ToHours = dVal
        End If
        Exit Function
    End If
    s = Trim$(CStr(rawVal))
    parts = Split(s, ":")
    CheckOps UBound(parts) >= 1 And UBound(parts) <= 2, ctx & T(" gi~1EDD kh~00F4ng h~1EE3p l~1EC7: ") & s
    CheckOps IsNumeric(parts(0)) And IsNumeric(parts(1)), ctx & T(" gi~1EDD kh~00F4ng h~1EE3p l~1EC7: ") & s
    hh = CDbl(parts(0))
    mm = CDbl(parts(1))
    ss = 0
    If UBound(parts) = 2 Then
        CheckOps IsNumeric(parts(2)), ctx & T(" gi~1EDD kh~00F4ng h~1EE3p l~1EC7: ") & s
        ss = CDbl(parts(2))
    End If
    ToHours = hh + mm / 60 + ss / 3600
End Function

Private Sub Prepare(ByRef routes As Variant, ByRef stops As Variant, ByRef net As Double)
    Dim r As Variant, o As Variant, seen As New Collection, idx As New Collection
    Dim paid As New Collection, hit() As Long, nr As Long, no As Long
    Dim i As Long, j As Long, pos As Long, key As String, v As String
    Dim expected As Long, msg As String
    r = GetSource(RS, "Vehicle_ID|vehicle_type|Trip|Shift|Num_Stops|Distance_km|Load_kg|Volume_m3|Fixed_Cost_Day_VND|Var_Cost_VND|Total_Cost_VND|Fill_Weight_%|Fill_Volume_%|Duration_min|Start_Time|End_Time")
    o = GetSource(OS, "Vehicle_ID|vehicle_type|Trip|Shift|ORD_ID|District|Zone|Arrival_time")
    nr = UBound(r, 1)
    no = UBound(o, 1)
    ReDim hit(1 To nr)
    net = 0
    expected = 0
    For i = 1 To nr
        key = KeyOf(r, i)
        msg = RS & " / " & key
        CheckOps ItemIndex(idx, key) = 0, T("Tr~00F9ng chuy~1EBFn ") & key
        idx.Add i, "k" & key
        For j = 3 To 14
            If j <> 4 Then
                CheckOps IsNumeric(r(i, j)), msg & T(" c~00F3 tr~01B0~1EDDng s~1ED1 kh~00F4ng h~1EE3p l~1EC7.")
                CheckOps CDbl(r(i, j)) >= 0, msg & T(" c~00F3 gi~00E1 tr~1ECB ~00E2m.")
            End If
        Next j
        CheckOps r(i, 3) >= 1 And r(i, 3) = Fix(r(i, 3)), msg & T(" sai l~01B0~1EE3t chuy~1EBFn.")
        CheckOps r(i, 5) > 0 And r(i, 5) = Fix(r(i, 5)), msg & T(" sai s~1ED1 ~0111~01A1n.")
        CheckOps Abs(r(i, 9) + r(i, 10) - r(i, 11)) < 0.51, msg & T(" l~1EC7ch chi ph~00ED.")
        v = Trim$(CStr(r(i, 1)))
        If r(i, 9) > 0 Then
            CheckOps r(i, 3) = 1 And ItemIndex(paid, v) = 0, msg & T(" sai chi ph~00ED c~1ED1 ~0111~1ECBnh.")
            paid.Add i, "k" & v
        End If
        net = net + CDbl(r(i, 11))
        expected = expected + CLng(r(i, 5))
    Next i
    For i = 1 To no
        key = KeyOf(o, i)
        pos = ItemIndex(idx, key)
        CheckOps pos > 0, T("Kh~00F4ng t~00ECm th~1EA5y chuy~1EBFn ") & key
        CheckOps o(i, 2) = r(pos, 2) And o(i, 4) = r(pos, 4), T("L~1EC7ch ca ho~1EB7c lo~1EA1i xe ~1EDF chuy~1EBFn ") & key
        v = Trim$(CStr(o(i, 5)))
        CheckOps ItemIndex(seen, v) = 0, T("Tr~00F9ng m~00E3 ~0111~01A1n ") & v
        seen.Add i, "k" & v
        hit(pos) = hit(pos) + 1
    Next i
    CheckOps no = expected, T("S~1ED1 ~0111i~1EC3m giao kh~00F4ng kh~1EDBp v~1EDBi s~1ED1 ~0111~01A1n.")
    ReDim routes(1 To nr, 1 To 17)
    ReDim stops(1 To no, 1 To 8)
    For i = 1 To nr
        CheckOps hit(i) = CLng(r(i, 5)), T("L~1EC7ch s~1ED1 ~0111~01A1n c~1EE7a chuy~1EBFn ") & KeyOf(r, i)
        For j = 1 To 16
            routes(i, j) = r(i, j)
        Next j
        routes(i, 2) = Readable(CStr(r(i, 2)))
        routes(i, 4) = ShiftLabel(CStr(r(i, 4)))
        routes(i, 12) = CDbl(r(i, 12)) / 100
        routes(i, 13) = CDbl(r(i, 13)) / 100
        routes(i, 17) = KeyOf(r, i)
    Next i
    For i = 1 To no
        For j = 1 To 8
            stops(i, j) = o(i, j)
        Next j
        stops(i, 2) = Readable(CStr(o(i, 2)))
        stops(i, 6) = Readable(CStr(o(i, 6)))
        stops(i, 7) = Readable(CStr(o(i, 7)))
    Next i
End Sub

Private Sub BuildPivotWorkbook()
    Dim wb As Workbook, oldP As Worksheet, p As Worksheet
    Dim a As Variant, b As Variant, cost As Double, failure As String
    Dim wasUpdating As Boolean, wasEvents As Boolean, wasAlerts As Boolean
    Dim done As Boolean, oldPName As String
    Set wb = ThisWorkbook
    wasUpdating = Application.ScreenUpdating
    wasEvents = Application.EnableEvents
    wasAlerts = Application.DisplayAlerts
    On Error GoTo Failed
    stepName = T("Ki~1EC3m tra d~1EEF li~1EC7u ngu~1ED3n")
    Set oldP = FetchSheet(PS)
    CheckOwner oldP
    CheckOps Not wb.ProtectStructure, T("C~1EA5u tr~00FAc s~1ED5 ~0111ang ~0111~01B0~1EE3c b~1EA3o v~1EC7.")
    Prepare a, b, cost
    Application.ScreenUpdating = False
    Application.EnableEvents = False
    wb.Activate
    stepName = T("T~1EA1o sheet ") & PS
    Set p = wb.Worksheets.Add(Before:=wb.Sheets(1))
    p.Range("A1").Value2 = SEAL
    p.Range("A1").NumberFormat = ";;;"
    p.Activate
    MakePivotsAndGantt p, a, b, cost
    stepName = T("Ho~00E0n t~1EA5t ") & PS
    If Not oldP Is Nothing Then
        oldPName = "prev_p_" & oldP.CodeName
        oldP.Name = oldPName
    End If
    p.Name = PS
    done = True
    Application.DisplayAlerts = False
    If Not oldP Is Nothing Then oldP.Delete
    p.Activate
    Application.GoTo p.Range("A1"), True
Finish:
    Application.DisplayAlerts = wasAlerts
    Application.EnableEvents = wasEvents
    Application.ScreenUpdating = wasUpdating
    If Len(failure) > 0 Then MsgBox failure, vbExclamation, "DispatchOps"
    Exit Sub
Failed:
    failure = stepName & vbCrLf & Err.Number & " - " & Err.Description
    On Error Resume Next
    If Not done Then
        Application.DisplayAlerts = False
        If Not p Is Nothing Then p.Delete
        If Len(oldPName) > 0 Then oldP.Name = PS
        If Not oldP Is Nothing Then oldP.Activate
    End If
    GoTo Finish
End Sub

' ---- Color Palette ----
Private Function Teal() As Long
    Teal = RGB(0, 128, 129)
End Function

Private Function TealChart() As Long
    TealChart = RGB(0, 148, 148)
End Function

Private Function Pink() As Long
    Pink = RGB(235, 87, 118)
End Function

Private Function Indigo() As Long
    Indigo = RGB(99, 102, 241)
End Function

Private Function Ink() As Long
    Ink = RGB(53, 65, 73)
End Function

Private Function CardBorder() As Long
    CardBorder = RGB(214, 224, 228)
End Function

Private Sub Grad(ByVal area As Range, ByVal c1 As Long, ByVal c2 As Long)
    Dim g As Object
    area.Interior.Color = c1
    On Error GoTo Solid
    area.Interior.Pattern = xlPatternLinearGradient
    Set g = area.Interior.Gradient
    g.Degree = 0
    g.ColorStops.Clear
    g.ColorStops.Add(0).Color = c1
    g.ColorStops.Add(1).Color = c2
    Exit Sub
Solid:
    area.Interior.Pattern = xlSolid
    area.Interior.Color = c1
End Sub

Private Sub Block(ByVal area As Range, ByVal label As String, ByVal pts As Double, ByVal col As Long, Optional ByVal strong As Boolean = True, Optional ByVal centered As Boolean = False)
    With area
        If .Cells.Count > 1 Then .Merge
        .Value2 = label
        .Font.Name = FACE
        .Font.Size = pts
        .Font.Color = col
        .Font.Bold = strong
        .VerticalAlignment = xlCenter
        If centered Then
            .HorizontalAlignment = xlCenter
        Else
            .HorizontalAlignment = xlLeft
            .IndentLevel = 1
        End If
    End With
End Sub

Private Sub Band(ByVal area As Range, ByVal s As String)
    area.RowHeight = 24
    Block area, s, 10.5, vbWhite
    Grad area, RGB(0, 123, 124), RGB(79, 167, 179)
End Sub

Private Sub SubBand(ByVal area As Range, ByVal s As String)
    area.RowHeight = 22
    Block area, s, 10, vbWhite
    Grad area, RGB(72, 92, 160), RGB(114, 134, 206)
End Sub

Private Sub StyleHeaderRow(ByVal rng As Range)
    With rng
        .Font.Name = FACE
        .Font.Size = 9.5
        .Font.Bold = True
        .Font.Color = Teal
        .Interior.Color = RGB(222, 242, 241)
        .HorizontalAlignment = xlCenter
        .VerticalAlignment = xlCenter
        .RowHeight = 21
    End With
End Sub

Private Sub StyleDataBorder(ByVal rng As Range)
    With rng.Borders
        .LineStyle = xlContinuous
        .Weight = xlThin
        .Color = RGB(214, 224, 228)
    End With
End Sub

' ---- PivotTable Engine ----
Private Function PivotSource(ByVal p As Worksheet, ByVal home As String, ByVal fieldList As String, ByRef data As Variant) As PivotCache
    Dim rng As Range, f As Variant, n As Long, i As Long, src As String
    f = Split(fieldList, "|")
    n = UBound(f) + 1
    Set rng = p.Range(home).Resize(UBound(data, 1) + 1, n)
    For i = 1 To n
        rng.Cells(1, i).Value2 = f(i - 1)
    Next i
    rng.Offset(1, 0).Resize(UBound(data, 1), n).Value2 = data
    With rng.Rows(1)
        .Interior.Color = Teal
        .Font.Color = vbWhite
        .Font.Bold = True
    End With
    rng.Columns.ColumnWidth = 16
    src = "'" & Replace(p.Name, "'", "''") & "'!" & rng.Address(True, True, xlR1C1)
    Set PivotSource = ThisWorkbook.PivotCaches.Create(xlDatabase, src)
End Function

Private Sub Measure(ByVal pt As PivotTable, ByVal field As String, ByVal caption As String, ByVal method As XlConsolidationFunction, ByVal fmt As String)
    Dim pf As PivotField
    Set pf = pt.AddDataField(pt.PivotFields(field), caption, method)
    pf.NumberFormat = fmt
End Sub

Private Function NewView(ByVal p As Worksheet, ByVal pc As PivotCache, ByVal rowNum As Long, ByVal field As String, ByVal title As String, ByVal tag As String, Optional ByVal orders As Boolean = False) As PivotTable
    Dim pt As PivotTable, cc As Long, nCols As Long, area As Range
    stepName = "PivotTable / " & field
    cc = 2: nCols = 12
    If orders Then cc = 15: nCols = 2
    Band p.Cells(rowNum - 1, cc).Resize(1, nCols), title
    Set pt = pc.CreatePivotTable(p.Cells(rowNum, cc), "dp_" & p.CodeName & "_" & tag)
    With pt
        .ManualUpdate = True
        .PivotFields(field).Orientation = xlRowField
        .PivotFields(field).Position = 1
        If orders Then
            Measure pt, "ORD_ID", T("S~1ED1 ~0111~01A1n"), xlCount, MONEY
        Else
            Measure pt, "Trip", T("Chuy~1EBFn"), xlCount, MONEY
            Measure pt, "Num_Stops", T("~0110~01A1n"), xlSum, MONEY
            Measure pt, "Distance_km", "Km", xlSum, DEC2
            Measure pt, "Load_kg", "Kg", xlSum, MONEY
            Measure pt, "Volume_m3", T("m~00B3"), xlSum, DEC2
            Measure pt, "Fixed_Cost_Day_VND", T("C~1ED1 ~0111~1ECBnh"), xlSum, MONEY
            Measure pt, "Var_Cost_VND", T("Bi~1EBFn ~0111~1ED5i"), xlSum, MONEY
            Measure pt, "Total_Cost_VND", T("T~1ED5ng (~0111)"), xlSum, MONEY
            Measure pt, "Fill_Weight", T("T~1EA3i TB"), xlAverage, PCT
            Measure pt, "Fill_Volume", T("Kh~1ED1i TB"), xlAverage, PCT
            Measure pt, "Duration_min", T("Ph~00FAt TB"), xlAverage, "#,##0.0"
            .DataPivotField.Orientation = xlColumnField
        End If
        .RowAxisLayout xlTabularRow
        .ColumnGrand = True
        .RowGrand = True
        .GrandTotalName = T("T~1ED5ng")
        .TableStyle2 = "PivotStyleLight16"
        .ShowTableStyleRowStripes = True
        .PreserveFormatting = True
        .HasAutoFormat = False
        .ManualUpdate = False
    End With
    If field = "District" Then pt.PivotFields(field).AutoSort xlDescending, pt.DataFields(1).Name
    On Error Resume Next
    Select Case field
        Case "Shift": pt.PivotFields(field).caption = T("Ca")
        Case "vehicle_type": pt.PivotFields(field).caption = T("Lo~1EA1i xe")
        Case "Vehicle_ID": pt.PivotFields(field).caption = T("M~00E3 xe")
        Case "Route_ID": pt.PivotFields(field).caption = T("Xe / l~01B0~1EE3t")
        Case "District": pt.PivotFields(field).caption = T("~0110~1ECBa b~00E0n")
        Case "Zone": pt.PivotFields(field).caption = T("Khu v~1EF1c")
    End Select
    pt.RowFields(1).EnableItemSelection = False
    On Error GoTo 0
    Set area = pt.TableRange1
    With area
        .Font.Name = FACE
        .Font.Size = 10
        .Font.Color = Ink
        .VerticalAlignment = xlCenter
        .RowHeight = 19
        .Rows(1).Font.Bold = True
        .Rows(1).Font.Color = Teal
        .Rows(1).Interior.Color = RGB(222, 242, 241)
        .Rows(1).RowHeight = 22
        .Rows(.Rows.Count).Interior.Color = RGB(201, 235, 233)
        .Rows(.Rows.Count).Font.Bold = True
        .Rows(.Rows.Count).Font.Color = Ink
    End With
    If Not orders Then
        ShadeRatio area.Cells(2, 10).Resize(area.Rows.Count - 2, 2)
    End If
    Set NewView = pt
End Function

Private Sub ShadeRatio(ByVal cellsToShade As Range)
    Dim cs As ColorScale
    On Error GoTo NoGradient
    Set cs = cellsToShade.FormatConditions.AddColorScale(3)
    With cs.ColorScaleCriteria(1)
        .Type = xlConditionValueNumber
        .value = 0
        .FormatColor.Color = RGB(249, 250, 254)
    End With
    With cs.ColorScaleCriteria(2)
        .Type = xlConditionValueNumber
        .value = 0.5
        .FormatColor.Color = RGB(218, 242, 252)
    End With
    With cs.ColorScaleCriteria(3)
        .Type = xlConditionValueNumber
        .value = 1
        .FormatColor.Color = RGB(162, 231, 201)
    End With
    With cellsToShade.FormatConditions.Add(xlCellValue, xlGreater, "=1")
        .Font.Bold = True
        .Font.Color = RGB(159, 29, 71)
        .Interior.Color = RGB(255, 209, 219)
        .SetFirstPriority
    End With
NoGradient:
End Sub

Private Function LastLine(ByVal pt As PivotTable) As Long
    LastLine = pt.TableRange1.Row + pt.TableRange1.Rows.Count - 1
End Function

' ---- Helper Tables ("Ban phu") for Custom Charts ----
Private Function BuildHelperTables(ByVal p As Worksheet, ByVal ptShift As PivotTable, ByVal ptType As PivotTable, ByVal ptVeh As PivotTable, ByVal ptZone As PivotTable, ByVal ptDist As PivotTable) As Long
    Dim sStart As Long, sEnd As Long, sTot As Long, nS As Long
    Dim vStart As Long, vEnd As Long, nV As Long
    Dim fStart As Long, fEnd As Long
    Dim zStart As Long, zEnd As Long, zTot As Long, nZ As Long
    Dim qStart As Long, qEnd As Long, topCount As Long
    Dim i As Long, rCur As Long, rowC As Long, rowDE As Long, rowGantt As Long
    Dim kpiLabels As Variant, kpiFormulas As Variant, kpiFmts As Variant
    Dim cTotRow As Long, dEndRow As Long, eEndRow As Long

    stepName = T("T~1EA1o c~00E1c b~1EA3ng ph~1EE5 (Helper Tables)")

    sStart = ptShift.TableRange1.Row + 1
    sEnd = LastLine(ptShift) - 1
    sTot = LastLine(ptShift)
    nS = sEnd - sStart + 1

    vStart = ptType.TableRange1.Row + 1
    vEnd = LastLine(ptType) - 1
    nV = vEnd - vStart + 1

    fStart = ptVeh.TableRange1.Row + 1
    fEnd = LastLine(ptVeh) - 1

    zStart = ptZone.TableRange1.Row + 1
    zEnd = LastLine(ptZone) - 1
    zTot = LastLine(ptZone)
    nZ = zEnd - zStart + 1

    qStart = ptDist.TableRange1.Row + 1
    qEnd = LastLine(ptDist) - 1
    topCount = qEnd - qStart + 1
    If topCount > 6 Then topCount = 6

    ' --- Ban phu A: KPI Tong hop (R7:S16) ---
    SubBand p.Range("R6:S6"), T("A. KPI t~1ED5ng h~1EE3p (t~1EEB Pivot)")
    kpiLabels = Array( _
        T("T~1ED5ng ~0111~01A1n"), _
        T("T~1ED5ng chuy~1EBFn"), _
        T("S~1ED1 xe ho~1EA1t ~0111~1ED9ng"), _
        T("~0110~01A1n / chuy~1EBFn"), _
        T("T~1ED5ng km"), _
        T("T~1ED5ng kg"), _
        T("T~1ED5ng m~00B3"), _
        T("T~1ED5ng chi ph~00ED (~0111)"), _
        T("Chi ph~00ED / ~0111~01A1n (~0111)"), _
        T("Th~1EDDi gian TB (ph~00FAt)") _
    )
    kpiFormulas = Array( _
        "=D" & sTot, _
        "=C" & sTot, _
        "=COUNTA(B" & fStart & ":B" & fEnd & ")", _
        "=IFERROR(D" & sTot & "/C" & sTot & ",0)", _
        "=E" & sTot, _
        "=F" & sTot, _
        "=G" & sTot, _
        "=J" & sTot, _
        "=IFERROR(J" & sTot & "/D" & sTot & ",0)", _
        "=M" & sTot _
    )
    kpiFmts = Array(MONEY, MONEY, MONEY, "0.0", DEC2, MONEY, DEC2, MONEY, MONEY, "0.0")
    For i = 0 To UBound(kpiLabels)
        rCur = 7 + i
        p.Cells(rCur, 18).Value2 = kpiLabels(i)
        p.Cells(rCur, 18).HorizontalAlignment = xlLeft
        p.Cells(rCur, 19).Formula = kpiFormulas(i)
        p.Cells(rCur, 19).NumberFormat = kpiFmts(i)
        p.Cells(rCur, 19).HorizontalAlignment = xlRight
        p.Cells(rCur, 19).Font.Bold = True
        p.Rows(rCur).RowHeight = 19
    Next i
    p.Range("R7:S16").Interior.Color = RGB(248, 250, 252)
    StyleDataBorder p.Range("R7:S16")

    ' --- Ban phu B: Ca xuat phat (U7:Y<7+nS>) ---
    SubBand p.Range("U6:Y6"), T("B. Ca xu~1EA5t ph~00E1t (s~1EA1ch nh~00E3n)")
    p.Range("U7:Y7").Value2 = Array( _
        T("Ca"), _
        T("Chuy~1EBFn"), _
        T("~0110~01A1n"), _
        T("Chi ph~00ED (Tr ~0111)"), _
        T("T~1EA3i TB (%)") _
    )
    StyleHeaderRow p.Range("U7:Y7")
    For i = 1 To nS
        rCur = 7 + i
        p.Cells(rCur, 21).Formula = "=IF(MID(B" & (sStart + i - 1) & ",2,2)="". "",MID(B" & (sStart + i - 1) & ",4,60),B" & (sStart + i - 1) & ")"
        p.Cells(rCur, 22).Formula = "=C" & (sStart + i - 1)
        p.Cells(rCur, 23).Formula = "=D" & (sStart + i - 1)
        p.Cells(rCur, 24).Formula = "=J" & (sStart + i - 1) & "/1000000"
        p.Cells(rCur, 25).Formula = "=K" & (sStart + i - 1)
        p.Cells(rCur, 22).NumberFormat = MONEY
        p.Cells(rCur, 23).NumberFormat = MONEY
        p.Cells(rCur, 24).NumberFormat = TR_M
        p.Cells(rCur, 25).NumberFormat = PCT
    Next i
    StyleDataBorder p.Range("U7:Y" & (7 + nS))

    ' --- Ban phu C: Loai xe (R19:W23 or dynamic below) ---
    rowC = 19
    If 7 + nS + 3 > rowC Then rowC = 7 + nS + 3
    SubBand p.Range("R" & (rowC - 1) & ":W" & (rowC - 1)), T("C. Lo~1EA1i xe (Tri~1EC7u ~0111 & T~1EF7 l~1EC7 TB)")
    p.Range("R" & rowC & ":W" & rowC).Value2 = Array( _
        T("Lo~1EA1i xe"), _
        T("C~1ED1 ~0111~1ECBnh (Tr)"), _
        T("Bi~1EBFn ~0111~1ED5i (Tr)"), _
        T("T~1ED5ng (Tr)"), _
        T("T~1EA3i TB (%)"), _
        T("Kh~1ED1i TB (%)") _
    )
    StyleHeaderRow p.Range("R" & rowC & ":W" & rowC)
    For i = 1 To nV
        rCur = rowC + i
        p.Cells(rCur, 18).Formula = "=B" & (vStart + i - 1)
        p.Cells(rCur, 19).Formula = "=H" & (vStart + i - 1) & "/1000000"
        p.Cells(rCur, 20).Formula = "=I" & (vStart + i - 1) & "/1000000"
        p.Cells(rCur, 21).Formula = "=J" & (vStart + i - 1) & "/1000000"
        p.Cells(rCur, 22).Formula = "=K" & (vStart + i - 1)
        p.Cells(rCur, 23).Formula = "=L" & (vStart + i - 1)
        p.Cells(rCur, 19).NumberFormat = TR_M
        p.Cells(rCur, 20).NumberFormat = TR_M
        p.Cells(rCur, 21).NumberFormat = TR_M
        p.Cells(rCur, 22).NumberFormat = PCT
        p.Cells(rCur, 23).NumberFormat = PCT
    Next i
    cTotRow = rowC + nV + 1
    p.Cells(cTotRow, 18).Value2 = T("T~1ED5ng")
    p.Cells(cTotRow, 19).Formula = "=SUM(S" & (rowC + 1) & ":S" & (rowC + nV) & ")"
    p.Cells(cTotRow, 20).Formula = "=SUM(T" & (rowC + 1) & ":T" & (rowC + nV) & ")"
    p.Cells(cTotRow, 21).Formula = "=SUM(U" & (rowC + 1) & ":U" & (rowC + nV) & ")"
    p.Cells(cTotRow, 22).Formula = "=K" & LastLine(ptType)
    p.Cells(cTotRow, 23).Formula = "=L" & LastLine(ptType)
    p.Range("S" & cTotRow & ":U" & cTotRow).NumberFormat = TR_M
    p.Range("V" & cTotRow & ":W" & cTotRow).NumberFormat = PCT
    With p.Range("R" & cTotRow & ":W" & cTotRow)
        .Font.Bold = True
        .Interior.Color = RGB(201, 235, 233)
    End With
    StyleDataBorder p.Range("R" & rowC & ":W" & cTotRow)

    ' --- Ban phu D: Khu vuc (R26:T29) ---
    rowDE = 26
    If cTotRow + 3 > rowDE Then rowDE = cTotRow + 3
    SubBand p.Range("R" & (rowDE - 1) & ":T" & (rowDE - 1)), T("D. Khu v~1EF1c (T~1EF7 tr~1ECDng)")
    p.Range("R" & rowDE & ":T" & rowDE).Value2 = Array( _
        T("Khu v~1EF1c"), _
        T("S~1ED1 ~0111~01A1n"), _
        T("T~1EF7 tr~1ECDng (%)") _
    )
    StyleHeaderRow p.Range("R" & rowDE & ":T" & rowDE)
    For i = 1 To nZ
        rCur = rowDE + i
        p.Cells(rCur, 18).Formula = "=O" & (zStart + i - 1)
        p.Cells(rCur, 19).Formula = "=P" & (zStart + i - 1)
        p.Cells(rCur, 20).Formula = "=IFERROR(P" & (zStart + i - 1) & "/P" & zTot & ",0)"
        p.Cells(rCur, 19).NumberFormat = MONEY
        p.Cells(rCur, 20).NumberFormat = PCT
    Next i
    dEndRow = rowDE + nZ + 1
    p.Cells(dEndRow, 18).Value2 = T("T~1ED5ng")
    p.Cells(dEndRow, 19).Formula = "=SUM(S" & (rowDE + 1) & ":S" & (rowDE + nZ) & ")"
    p.Cells(dEndRow, 20).Formula = "=SUM(T" & (rowDE + 1) & ":T" & (rowDE + nZ) & ")"
    p.Cells(dEndRow, 19).NumberFormat = MONEY
    p.Cells(dEndRow, 20).NumberFormat = PCT
    With p.Range("R" & dEndRow & ":T" & dEndRow)
        .Font.Bold = True
        .Interior.Color = RGB(201, 235, 233)
    End With
    StyleDataBorder p.Range("R" & rowDE & ":T" & dEndRow)

    ' --- Ban phu E: Top 6 Quan, huyen (V26:W32) ---
    SubBand p.Range("V" & (rowDE - 1) & ":W" & (rowDE - 1)), T("E. Top 6 ~0111~1ECBa b~00E0n")
    p.Range("V" & rowDE & ":W" & rowDE).Value2 = Array( _
        T("~0110~1ECBa b~00E0n"), _
        T("S~1ED1 ~0111~01A1n") _
    )
    StyleHeaderRow p.Range("V" & rowDE & ":W" & rowDE)
    For i = 1 To topCount
        rCur = rowDE + i
        p.Cells(rCur, 22).Formula = "=O" & (qStart + i - 1)
        p.Cells(rCur, 23).Formula = "=P" & (qStart + i - 1)
        p.Cells(rCur, 23).NumberFormat = MONEY
    Next i
    eEndRow = rowDE + topCount
    StyleDataBorder p.Range("V" & rowDE & ":W" & eEndRow)

    rowGantt = 35
    If dEndRow + 3 > rowGantt Then rowGantt = dEndRow + 3
    If eEndRow + 3 > rowGantt Then rowGantt = eEndRow + 3
    BuildHelperTables = rowGantt
End Function

' ---- Multi-Trip Gantt Matrix & Stacked Bar Chart ----
Private Sub BuildGanttMatrixAndChart(ByVal p As Worksheet, ByRef a As Variant, ByVal headerRow As Long)
    Dim vIds() As String, vTypes() As String
    Dim seen As New Collection
    Dim nVeh As Long, i As Long, j As Long, k As Long
    Dim vid As String, vtype As String, tmp As String, tripNum As Long
    Dim t1s() As Double, t1e() As Double, t2s() As Double, t2e() As Double, t3s() As Double, t3e() As Double
    Dim has1() As Boolean, has2() As Boolean, has3() As Boolean
    Dim stHr As Double, enHr As Double, gap12 As Double, gap23 As Double
    Dim d1 As Double, d2 As Double, d3 As Double
    Dim out() As Variant, dataStart As Long, dataEnd As Long
    Dim anchor As Range, co As ChartObject, ch As Chart, ser As Series
    Dim durFmt As String

    stepName = T("T~1EA1o b~1EA3ng v~00E0 bi~1EC3u ~0111~1ED3 Gantt")

    ' Collect unique vehicles
    ReDim vIds(1 To UBound(a, 1))
    nVeh = 0
    For i = 1 To UBound(a, 1)
        vid = Trim$(CStr(a(i, 1)))
        If ItemIndex(seen, vid) = 0 Then
            nVeh = nVeh + 1
            seen.Add nVeh, "k" & vid
            vIds(nVeh) = vid
        End If
    Next i
    ReDim Preserve vIds(1 To nVeh)

    ' Sort Vehicle_ID ascending
    For i = 1 To nVeh - 1
        For j = i + 1 To nVeh
            If StrComp(vIds(i), vIds(j), vbTextCompare) > 0 Then
                tmp = vIds(i)
                vIds(i) = vIds(j)
                vIds(j) = tmp
            End If
        Next j
    Next i

    ' Rebuild sorted index map
    Set seen = New Collection
    For i = 1 To nVeh
        seen.Add i, "k" & vIds(i)
    Next i

    ReDim vTypes(1 To nVeh)
    ReDim t1s(1 To nVeh): ReDim t1e(1 To nVeh): ReDim has1(1 To nVeh)
    ReDim t2s(1 To nVeh): ReDim t2e(1 To nVeh): ReDim has2(1 To nVeh)
    ReDim t3s(1 To nVeh): ReDim t3e(1 To nVeh): ReDim has3(1 To nVeh)

    For i = 1 To UBound(a, 1)
        vid = Trim$(CStr(a(i, 1)))
        k = ItemIndex(seen, vid)
        vtype = CStr(a(i, 2))
        vTypes(k) = vtype
        tripNum = CLng(a(i, 3))
        stHr = ToHours(a(i, 15), RS & " / " & vid & " / T" & tripNum & " Start")
        enHr = ToHours(a(i, 16), RS & " / " & vid & " / T" & tripNum & " End")
        CheckOps enHr >= stHr - 0.001, RS & " / " & vid & " / T" & tripNum & T(" gi~1EDD k~1EBFt th~00FAc nh~1ECF h~01A1n gi~1EDD b~1EAFt ~0111~1EA7u.")
        If enHr < stHr Then enHr = stHr
        Select Case tripNum
            Case 1
                t1s(k) = stHr: t1e(k) = enHr: has1(k) = True
            Case 2
                t2s(k) = stHr: t2e(k) = enHr: has2(k) = True
            Case 3
                t3s(k) = stHr: t3e(k) = enHr: has3(k) = True
        End Select
    Next i

    ReDim out(1 To nVeh, 1 To 9)
    For k = 1 To nVeh
        d1 = 0: d2 = 0: d3 = 0: gap12 = 0: gap23 = 0
        If has1(k) Then d1 = Round(t1e(k) - t1s(k), 4)
        If has2(k) Then
            d2 = Round(t2e(k) - t2s(k), 4)
            If has1(k) Then
                gap12 = Round(t2s(k) - t1e(k), 4)
                If gap12 < 0 Then gap12 = 0
            End If
        End If
        If has3(k) Then
            d3 = Round(t3e(k) - t3s(k), 4)
            If has2(k) Then
                gap23 = Round(t3s(k) - t2e(k), 4)
                If gap23 < 0 Then gap23 = 0
            End If
        End If
        out(k, 1) = vIds(k)
        out(k, 2) = vTypes(k)
        out(k, 3) = vIds(k) & " (" & Replace(vTypes(k), T("Xe t~1EA3i "), "") & ")"
        out(k, 4) = Round(t1s(k), 4)
        out(k, 5) = d1
        out(k, 6) = gap12
        out(k, 7) = d2
        out(k, 8) = gap23
        out(k, 9) = d3
    Next k

    SubBand p.Range("R" & (headerRow - 1) & ":Z" & (headerRow - 1)), T("F. D~1EEF li~1EC7u Gantt ~0111a chuy~1EBFn (gi~1EDD th~1EADp ph~00E2n)")
    p.Range("R" & headerRow & ":Z" & headerRow).Value2 = Array( _
        "Vehicle_ID", _
        T("Lo~1EA1i xe"), _
        T("Nh~00E3n tr~1EE5c"), _
        T("B~1EAFt ~0111~1EA7u L1"), _
        T("L~01B0~1EE3t 1 (h)"), _
        T("Ngh~1EC9 1~21922"), _
        T("L~01B0~1EE3t 2 (h)"), _
        T("Ngh~1EC9 2~21923"), _
        T("L~01B0~1EE3t 3 (h)") _
    )
    StyleHeaderRow p.Range("R" & headerRow & ":Z" & headerRow)

    dataStart = headerRow + 1
    dataEnd = headerRow + nVeh
    p.Range("R" & dataStart).Resize(nVeh, 9).Value2 = out
    p.Range("U" & dataStart & ":Z" & dataEnd).NumberFormat = "0.00"
    StyleDataBorder p.Range("R" & headerRow & ":Z" & dataEnd)
    p.Range("R" & dataStart & ":Z" & dataEnd).RowHeight = 19

    ' --- Create Native Stacked Bar Gantt Chart at AB6:AN36 ---
    Set anchor = p.Range("AB6:AN" & WorksheetFunction.Max(36, dataEnd))
    Set co = p.ChartObjects.Add(anchor.Left, anchor.Top, anchor.width, anchor.Height)
    co.Name = "FleetGantt"
    co.Placement = xlFreeFloating
    Set ch = co.Chart

    With ch
        .ChartType = xlBarStacked
        Do While .SeriesCollection.Count > 0
            .SeriesCollection(1).Delete
        Loop
        .PlotVisibleOnly = True
        .HasTitle = True
        .ChartTitle.Text = T("L~1ECACH TR~00CCNH ~0110A CHUY~1EBEN THEO XE (GANTT CHART)")
        .ChartTitle.Font.Name = FACE
        .ChartTitle.Font.Size = 12.5
        .ChartTitle.Font.Bold = True
        .ChartTitle.Font.Color = Ink

        .ChartArea.Format.Fill.Visible = msoTrue
        .ChartArea.Format.Fill.Solid
        .ChartArea.Format.Fill.ForeColor.RGB = vbWhite
        .ChartArea.Format.Line.Visible = msoTrue
        .ChartArea.Format.Line.ForeColor.RGB = CardBorder
        .ChartArea.Format.Line.Weight = 0.75
        On Error Resume Next
        .ChartArea.RoundedCorners = True
        .PlotArea.Format.Fill.Visible = msoFalse
        .PlotArea.Format.Line.Visible = msoFalse
        On Error GoTo 0
    End With

    AddGanttSeries ch, T("B~1EAFt ~0111~1EA7u L1"), p.Range("T" & dataStart & ":T" & dataEnd), p.Range("U" & dataStart & ":U" & dataEnd), -1, False
    AddGanttSeries ch, T("L~01B0~1EE3t 1"), p.Range("T" & dataStart & ":T" & dataEnd), p.Range("V" & dataStart & ":V" & dataEnd), TealChart, True
    AddGanttSeries ch, T("Ngh~1EC9 1~21922"), p.Range("T" & dataStart & ":T" & dataEnd), p.Range("W" & dataStart & ":W" & dataEnd), -1, False
    AddGanttSeries ch, T("L~01B0~1EE3t 2"), p.Range("T" & dataStart & ":T" & dataEnd), p.Range("X" & dataStart & ":X" & dataEnd), Pink, True
    AddGanttSeries ch, T("Ngh~1EC9 2~21923"), p.Range("T" & dataStart & ":T" & dataEnd), p.Range("Y" & dataStart & ":Y" & dataEnd), -1, False
    AddGanttSeries ch, T("L~01B0~1EE3t 3"), p.Range("T" & dataStart & ":T" & dataEnd), p.Range("Z" & dataStart & ":Z" & dataEnd), Indigo, True

    With ch
        .ChartGroups(1).GapWidth = 45
        .ChartGroups(1).Overlap = 100
        With .Axes(xlCategory)
            .ReversePlotOrder = True
            .TickLabels.Font.Name = FACE
            .TickLabels.Font.Size = 9
            .TickLabels.Font.Color = Ink
            .MajorTickMark = xlTickMarkNone
            .MinorTickMark = xlTickMarkNone
            .Format.Line.Visible = msoTrue
            .Format.Line.ForeColor.RGB = CardBorder
        End With
        With .Axes(xlValue)
            .MinimumScale = 5
            .MaximumScale = 24
            .MajorUnit = 1
            .TickLabels.NumberFormat = "0""h"""
            .TickLabels.Font.Name = FACE
            .TickLabels.Font.Size = 9
            .TickLabels.Font.Color = Ink
            .HasMajorGridlines = True
            .MajorGridlines.Format.Line.ForeColor.RGB = RGB(226, 232, 240)
            .MajorGridlines.Format.Line.Weight = 0.5
            .MajorTickMark = xlTickMarkNone
            .Format.Line.Visible = msoFalse
            .Crosses = xlAxisCrossesMinimum
        End With
        .HasLegend = True
        .Legend.Position = xlLegendPositionBottom
        .Legend.Font.Name = FACE
        .Legend.Font.Size = 9.5
        .Legend.Font.Color = Ink
        On Error Resume Next
        .Legend.LegendEntries(5).Delete
        .Legend.LegendEntries(3).Delete
        .Legend.LegendEntries(1).Delete
        On Error GoTo 0
    End With
End Sub

Private Sub AddGanttSeries(ByVal ch As Chart, ByVal serName As String, ByVal cats As Range, ByVal vals As Range, ByVal fillCol As Long, ByVal showLbl As Boolean)
    Dim ser As Series, lblFmt As String
    Set ser = ch.SeriesCollection.NewSeries
    ser.Name = serName
    ser.XValues = cats
    ser.Values = vals
    If fillCol < 0 Then
        ser.Format.Fill.Visible = msoFalse
        ser.Format.Line.Visible = msoFalse
    Else
        ser.Format.Fill.Visible = msoTrue
        ser.Format.Fill.Solid
        ser.Format.Fill.ForeColor.RGB = fillCol
        ser.Format.Line.Visible = msoFalse
    End If
    If showLbl Then
        ser.ApplyDataLabels
        lblFmt = "0.0""h"";;"""""
        With ser.DataLabels
            .ShowValue = True
            .NumberFormatLinked = False
#If Mac Then
            .NumberFormat = Replace("0.0""h"";;""""", ".", Application.International(xlDecimalSeparator))
#Else
            .NumberFormat = "0.0""h"";;"""""
#End If
            .Position = xlLabelPositionCenter
            .Font.Name = FACE
            .Font.Size = 8.5
            .Font.Bold = True
            .Font.Color = vbWhite
        End With
    End If
End Sub

' ---- Main Sheet Builder ----
Private Sub MakePivotsAndGantt(ByVal p As Worksheet, ByRef a As Variant, ByRef b As Variant, ByVal net As Double)
    Dim cr As PivotCache, co As PivotCache
    Dim ptShift As PivotTable, ptType As PivotTable, ptVeh As PivotTable
    Dim ptTrip As PivotTable, ptZone As PivotTable, ptDist As PivotTable
    Dim lastS As Long, mx As Long, rowGantt As Long

    stepName = T("Chu~1EA9n b~1ECB b~1EA3ng ngu~1ED3n PivotTable")
    ActiveWindow.DisplayGridlines = False
    ActiveWindow.Zoom = 80
    p.Tab.Color = RGB(97, 105, 210)
    mx = 60 + 3 * UBound(a, 1)
    With p.Range("A1:AN" & mx)
        .Font.Name = FACE
        .Font.Size = 10
        .Font.Color = Ink
        .VerticalAlignment = xlCenter
    End With
    p.Rows(1).RowHeight = 6
    p.Rows(2).RowHeight = 36
    p.Rows(3).RowHeight = 21
    p.Rows(4).RowHeight = 21
    p.Rows(5).RowHeight = 8

    Block p.Range("B2:AN2"), T("B~00C1O C~00C1O PIVOTTABLE, B~1EA2NG PH~1EE4 & GANTT ~0110A CHUY~1EBEN"), 19, vbWhite
    Grad p.Range("B2:AN2"), RGB(57, 163, 112), RGB(103, 182, 206)
    Block p.Range("B3:M3"), T("6 PivotTable ch~00EDnh t~1EEB route_data v~00E0 ga_routes_excel_ready"), 10, Teal
    Block p.Range("B4:M4"), T("Nh~1EA5p ~0111~00FAp v~00E0o s~1ED1 trong PivotTable ~0111~1EC3 xem chi ti~1EBFt. T~1EA3i/kh~1ED1i l~00E0 t~1EF7 l~1EC7 l~1EA5p ~0111~1EA7y TB m~1ED7i chuy~1EBFn."), 9.5, Ink, False
    Block p.Range("O3:P3"), T("~0110~01A1n theo ~0111~1ECBa b~00E0n"), 10.5, Teal
    Block p.Range("O4:P4"), OS, 9.5, Ink, False
    Block p.Range("R3:Z3"), T("B~1EA3ng ph~1EE5 (Helper Tables) s~1EB5n s~00E0ng v~1EBD bi~1EC3u ~0111~1ED3"), 10.5, RGB(72, 92, 160)
    Block p.Range("R4:Z4"), T("C~00E1c b~1EA3ng n~00E0y t~1EF1 li~00EAn k~1EBFt c~00F4ng th~1EE9c sang PivotTable b~00EAn tr~00E1i."), 9.5, Ink, False
    Block p.Range("AB3:AN3"), T("Bi~1EC3u ~0111~1ED3 Gantt ~0111a chuy~1EBFn (05:00 - 24:00)"), 10.5, Teal
    Block p.Range("AB4:AN4"), T("Ngu~1ED3n tr~1EF1c ti~1EBFp t~1EEB b~1EA3ng F (R35:Z). B~1EA1n c~00F3 th~1EC3 copy bi~1EC3u ~0111~1ED3 sang sheet kh~00E1c."), 9.5, Ink, False

    ' Place hidden PivotCache backing sources safely at BA2 & BS2 (cols R:AN stay 100% visible)
    Set cr = PivotSource(p, "BA2", "Vehicle_ID|vehicle_type|Trip|Shift|Num_Stops|Distance_km|Load_kg|Volume_m3|Fixed_Cost_Day_VND|Var_Cost_VND|Total_Cost_VND|Fill_Weight|Fill_Volume|Duration_min|Start_Time|End_Time|Route_ID", a)
    Set co = PivotSource(p, "BS2", "Vehicle_ID|vehicle_type|Trip|Shift|ORD_ID|District|Zone|Arrival_time", b)
    p.Range("BO3:BP" & UBound(a, 1) + 2).NumberFormat = "hh:mm"
    p.Range("BL3:BM" & UBound(a, 1) + 2).NumberFormat = PCT
    p.Range("BZ3:BZ" & UBound(b, 1) + 2).NumberFormat = "hh:mm"
    p.Range("BA1").Value2 = RS
    p.Range("BS1").Value2 = OS

    Set ptShift = NewView(p, cr, 7, "Shift", T("01    Ca xu~1EA5t ph~00E1t"), "Shift")
    Set ptType = NewView(p, cr, LastLine(ptShift) + 4, "vehicle_type", T("02    Lo~1EA1i xe"), "Type")
    Set ptVeh = NewView(p, cr, LastLine(ptType) + 4, "Vehicle_ID", T("03    Hi~1EC7u su~1EA5t t~1EEBng xe"), "Vehicle")
    Set ptTrip = NewView(p, cr, LastLine(ptVeh) + 4, "Route_ID", T("04    Chi ti~1EBFt theo m~00E3 xe v~00E0 l~01B0~1EE3t ch~1EA1y"), "Trip")
    Set ptZone = NewView(p, co, 7, "Zone", T("05    Khu v~1EF1c"), "Zone", True)
    Set ptDist = NewView(p, co, LastLine(ptZone) + 5, "District", T("06    Qu~1EADn, huy~1EC7n"), "District", True)

    stepName = T("~0110~1ED1i so~00E1t t~1ED5ng PivotTable")
    lastS = LastLine(ptShift)
    CheckOps Abs(p.Cells(lastS, 10).Value2 - net) < 0.5, T("T~1ED5ng chi ph~00ED kh~00F4ng kh~1EDBp d~1EEF li~1EC7u chuy~1EBFn.")
    CheckOps p.Cells(lastS, 4).Value2 = UBound(b, 1), T("T~1ED5ng s~1ED1 ~0111~01A1n ch~01B0a kh~1EDBp.")
    CheckOps p.Cells(LastLine(ptDist), 16).Value2 = UBound(b, 1), T("S~1ED1 ~0111~01A1n theo qu~1EADn ch~01B0a kh~1EDBp.")

    ' Visible Helper Tables (R:W)
    rowGantt = BuildHelperTables(p, ptShift, ptType, ptVeh, ptZone, ptDist)

    ' Set clean column widths
    p.Columns("A").ColumnWidth = 2
    p.Columns("B").ColumnWidth = 20
    p.Columns("C:D").ColumnWidth = 10
    p.Columns("E:G").ColumnWidth = 11.5
    p.Columns("H:J").ColumnWidth = 15
    p.Columns("K:M").ColumnWidth = 11
    p.Columns("N").ColumnWidth = 2.4
    p.Columns("O").ColumnWidth = 18
    p.Columns("P").ColumnWidth = 10
    p.Columns("Q").ColumnWidth = 3
    p.Columns("R").ColumnWidth = 19
    p.Columns("S").ColumnWidth = 14
    p.Columns("T").ColumnWidth = 16
    p.Columns("U").ColumnWidth = 12
    p.Columns("V").ColumnWidth = 14
    p.Columns("W").ColumnWidth = 11
    p.Columns("X").ColumnWidth = 11
    p.Columns("Y").ColumnWidth = 11
    p.Columns("Z").ColumnWidth = 11
    p.Columns("AA").ColumnWidth = 2.4
    p.Columns("AB:AN").ColumnWidth = 7.2

    ' Hide ONLY the PivotCache source tables (AZ:CA)
    p.Range("AZ:CA").EntireColumn.Hidden = True

    ' Build Multi-Trip Gantt Matrix (R35:Z<last>) and Chart (AB6:AN36)
    BuildGanttMatrixAndChart p, a, rowGantt

    p.Calculate
    ActiveWindow.SplitColumn = 0
    ActiveWindow.SplitRow = 4
    ActiveWindow.FreezePanes = True
End Sub

' =====================================================================
' SLICER CREATION & STYLING (DispatchTeal theme, Mac & Windows safe)
' =====================================================================
Public Sub CreateStyledSlicers()
    Dim wb As Workbook, pSh As Worksheet, targetSh As Worksheet
    Dim pt As PivotTable, ptRoute As PivotTable, ptOrder As PivotTable
    Dim sStyle As String
    Dim xPos As Double, yPos As Double, wPt As Double, gapPt As Double
    Dim okCount As Long

    Set wb = ThisWorkbook
    Set pSh = GetSheet(PS)
    If pSh Is Nothing Then
        MsgBox T("Kh~00F4ng t~00ECm th~1EA5y sheet ") & PS & ".", vbExclamation, "DispatchOps Slicer"
        Exit Sub
    End If

    ' Dat slicer tren sheet Dashboard (neu co), hoac ngay tren sheet dang mo
    Set targetSh = GetTargetSheet()

    ' Tim PivotTable dai dien cho 2 nguon du lieu (route_data & ga_routes_excel_ready)
    For Each pt In pSh.PivotTables
        If HasField(pt, "Zone") Or HasField(pt, "ORD_ID") Then
            If ptOrder Is Nothing Then Set ptOrder = pt
        Else
            If ptRoute Is Nothing Then Set ptRoute = pt
        End If
    Next pt

    If ptRoute Is Nothing And ptOrder Is Nothing Then
        MsgBox T("Kh~00F4ng t~00ECm th~1EA5y PivotTable n~00E0o tr~00EAn ") & PS & ".", vbExclamation, "DispatchOps Slicer"
        Exit Sub
    End If

    Application.ScreenUpdating = False
    On Error GoTo ErrHandler

    ' Tao style mau Teal hien dai (fallback an toan tren Mac cu)
    sStyle = EnsureSlicerStyle(wb)

    ' Xoa cac slicer cu do macro nay tao truoc do (tranh trung lap)
    RemoveOldDispatchSlicers targetSh

    ' Vi tri & kich thuoc mac dinh (chinh sua nhanh o day)
    xPos = 24
    yPos = 86
    wPt = 210
    gapPt = 10
    okCount = 0

    ' 1. Shift (Ca xuat phat) - 3 nut ngang
    If Not ptRoute Is Nothing Then
        If HasField(ptRoute, "Shift") Then
            yPos = AddNiceSlicer(wb, pSh, targetSh, ptRoute, "Shift", T("CA XU~1EA4T PH~00C1T"), sStyle, xPos, yPos, wPt, 74, 3, True) + gapPt
            okCount = okCount + 1
        End If
        ' 2. vehicle_type (Loai xe) - 1 cot (3 dong sach se cho ten dai)
        If HasField(ptRoute, "vehicle_type") Then
            yPos = AddNiceSlicer(wb, pSh, targetSh, ptRoute, "vehicle_type", T("LO~1EA0I XE"), sStyle, xPos, yPos, wPt, 118, 1, True) + gapPt
            okCount = okCount + 1
        End If
        ' 3. Trip (Luot chay) - 3 nut ngang
        If HasField(ptRoute, "Trip") Then
            yPos = AddNiceSlicer(wb, pSh, targetSh, ptRoute, "Trip", T("L~01AF~1EE2T CH~1EA0Y"), sStyle, xPos, yPos, wPt, 74, 3, True) + gapPt
            okCount = okCount + 1
        End If
    End If

    ' 4. Zone (Khu vuc) - 2 nut ngang (tu nguon ga_routes_excel_ready)
    If Not ptOrder Is Nothing Then
        If HasField(ptOrder, "Zone") Then
            yPos = AddNiceSlicer(wb, pSh, targetSh, ptOrder, "Zone", T("KHU V~1EF0C"), sStyle, xPos, yPos, wPt, 74, 2, False) + gapPt
            okCount = okCount + 1
        End If
    End If

    targetSh.Activate
    Application.ScreenUpdating = True
    MsgBox T("~0110~00E3 t~1EA1o & trang tr~00ED ") & okCount & T(" Slicer tr~00EAn sheet '") & targetSh.Name & "'!", vbInformation, "DispatchOps Slicer"
    Exit Sub

ErrHandler:
    Application.ScreenUpdating = True
    MsgBox T("L~1ED7i khi t~1EA1o Slicer: ") & Err.Number & " - " & Err.Description, vbExclamation, "DispatchOps Slicer"
End Sub

Public Sub StyleExistingSlicers()
    Dim wb As Workbook, targetSh As Worksheet
    Dim sc As SlicerCache, sl As Slicer
    Dim sStyle As String, cnt As Long

    Set wb = ThisWorkbook
    Set targetSh = ActiveSheet
    Application.ScreenUpdating = False
    On Error GoTo ErrHandler

    sStyle = EnsureSlicerStyle(wb)
    cnt = 0

    For Each sc In wb.SlicerCaches
        For Each sl In sc.Slicers
            If sl.Parent.Name = targetSh.Name Then
                ApplySingleSlicerPolish sl, sStyle
                cnt = cnt + 1
            End If
        Next sl
    Next sc

    Application.ScreenUpdating = True
    If cnt = 0 Then
        MsgBox T("Kh~00F4ng c~00F3 Slicer n~00E0o tr~00EAn sheet '") & targetSh.Name & T("'. B~1EA1n c~00F3 th~1EC3 ch~1EA1y CreateStyledSlicers ~0111~1EC3 t~1EA1o m~1EDBi."), vbInformation, "DispatchOps Slicer"
    Else
        MsgBox T("~0110~00E3 l~00E0m ~0111~1EB9p ") & cnt & T(" Slicer tr~00EAn sheet '") & targetSh.Name & "'!", vbInformation, "DispatchOps Slicer"
    End If
    Exit Sub

ErrHandler:
    Application.ScreenUpdating = True
    MsgBox T("L~1ED7i khi trang tr~00ED Slicer: ") & Err.Number & " - " & Err.Description, vbExclamation, "DispatchOps Slicer"
End Sub

' ---- Helper: Build sleek DispatchTeal SlicerStyle (100% Mac & Windows safe) ----
Private Function EnsureSlicerStyle(ByVal wb As Workbook) As String
    Dim st As Object
    Dim colTeal As Long, colTealDark As Long, colHover As Long
    Dim colBtnBg As Long, colBorder As Long, colInk As Long, colMuted As Long

    colTeal = RGB(0, 128, 129)        ' #008081 - mau chinh
    colTealDark = RGB(0, 102, 104)    ' #006668 - hover khi da chon
    colHover = RGB(204, 240, 240)     ' #CCF0F0 - hover chua chon
    colBtnBg = RGB(241, 245, 249)     ' #F1F5F9 - nen nut chua chon
    colBorder = RGB(214, 224, 228)    ' #D6E0E4 - vien nhe
    colInk = RGB(53, 65, 73)          ' #354149 - chu dam
    colMuted = RGB(148, 163, 184)     ' #94A3B8 - muc khong co du lieu

    On Error Resume Next
    Set st = wb.TableStyles(STYLE_NAME)
    On Error GoTo 0

    If st Is Nothing Then
        On Error GoTo FallbackStyle
        Set st = wb.TableStyles.Add(STYLE_NAME)
    End If

    On Error Resume Next
    st.ShowAsAvailableSlicerStyle = True
    st.ShowAsAvailableTableStyle = False
    st.ShowAsAvailablePivotTableStyle = False
    On Error GoTo 0

    ' XlTableStyleElementType numeric values (safe on both Mac & Windows):
    ' 0=WholeTable, 1=HeaderRow, 28=UnselectedWithData, 29=UnselectedNoData
    ' 30=SelectedWithData, 31=SelectedNoData, 32=HoverUnselectedWithData, 33=HoverSelectedWithData
    ' Pass borderCol = -1 to remove ugly outer borders completely
    StyleElem st, 0, vbWhite, colInk, False, 9.5, -1
    StyleElem st, 1, colTeal, vbWhite, True, 9.5, -1
    StyleElem st, 30, colTeal, vbWhite, True, 9.5, -1
    StyleElem st, 28, colBtnBg, colInk, False, 9.5, -1
    StyleElem st, 31, RGB(153, 204, 204), vbWhite, False, 9, -1
    StyleElem st, 29, RGB(248, 250, 252), colMuted, False, 9, -1
    StyleElem st, 33, colTealDark, vbWhite, True, 9.5, -1
    StyleElem st, 32, colHover, colTeal, True, 9.5, -1

    EnsureSlicerStyle = STYLE_NAME
    Exit Function

FallbackStyle:
    EnsureSlicerStyle = "SlicerStyleLight2"
End Function

Private Sub StyleElem(ByVal st As Object, ByVal elemType As Long, ByVal bgCol As Long, ByVal fgCol As Long, ByVal isBold As Boolean, ByVal fSize As Double, ByVal borderCol As Long)
    On Error Resume Next
    With st.TableStyleElements(elemType)
        .Interior.Color = bgCol
        .Font.Name = FACE
        .Font.Size = fSize
        .Font.Color = fgCol
        .Font.Bold = isBold
        If borderCol < 0 Then
            .Borders.LineStyle = xlLineStyleNone
        Else
            With .Borders
                .LineStyle = xlContinuous
                .Weight = xlThin
                .Color = borderCol
            End With
        End If
    End With
    On Error GoTo 0
End Sub

Private Function AddNiceSlicer(ByVal wb As Workbook, ByVal pSh As Worksheet, ByVal targetSh As Worksheet, ByVal ptMain As PivotTable, ByVal fieldName As String, ByVal captionTxt As String, ByVal styleName As String, ByVal xPos As Double, ByVal yPos As Double, ByVal wPt As Double, ByVal hPt As Double, ByVal nCols As Long, ByVal connectRouteGroup As Boolean) As Double
    Dim sc As SlicerCache, sl As Slicer, ptOther As PivotTable
    Dim cacheName As String, slcName As String

    cacheName = "SC_Dispatch_" & fieldName
    slcName = SLICER_PREFIX & fieldName

    ' Dung lai SlicerCache neu da ton tai, neu chua thi tao moi
    On Error Resume Next
    Set sc = wb.SlicerCaches(cacheName)
    On Error GoTo 0

    If sc Is Nothing Then
        On Error Resume Next
        Set sc = wb.SlicerCaches.Add2(ptMain, fieldName, cacheName)
        If sc Is Nothing Then
            Set sc = wb.SlicerCaches.Add(ptMain, fieldName, cacheName)
        End If
        On Error GoTo 0
    End If

    If sc Is Nothing Then
        AddNiceSlicer = yPos
        Exit Function
    End If

    ' Ket noi tat ca PivotTable cung nguon du lieu
    For Each ptOther In pSh.PivotTables
        If connectRouteGroup Then
            If Not (HasField(ptOther, "Zone") Or HasField(ptOther, "ORD_ID")) Then
                On Error Resume Next
                sc.PivotTables.AddPivotTable ptOther
                On Error GoTo 0
            End If
        Else
            If HasField(ptOther, "Zone") Or HasField(ptOther, "ORD_ID") Then
                On Error Resume Next
                sc.PivotTables.AddPivotTable ptOther
                On Error GoTo 0
            End If
        End If
    Next ptOther

    Set sl = sc.Slicers.Add(targetSh, , slcName, captionTxt, yPos, xPos, wPt, hPt)
    With sl
        .Style = styleName
        .NumberOfColumns = nCols
        .RowHeight = 24
        .DisableMoveResizeUI = False
        .DisplayHeader = True
        .Shape.Placement = xlFreeFloating
        On Error Resume Next
        .Shape.Line.Visible = msoFalse
        On Error GoTo 0
    End With

    ' An cac muc rong/khong con du lieu xuong cuoi cho gon
    On Error Resume Next
    sc.CrossFilterType = xlSlicerCrossFilterShowItemsWithDataAtTop
    sc.ShowAllItems = False
    On Error GoTo 0

    AddNiceSlicer = yPos + hPt
End Function

Private Sub ApplySingleSlicerPolish(ByVal sl As Slicer, ByVal styleName As String)
    On Error Resume Next
    sl.Style = styleName
    sl.RowHeight = 24
    sl.DisplayHeader = True
    sl.Shape.Placement = xlFreeFloating
    sl.Shape.Line.Visible = msoFalse
    sl.SlicerCache.CrossFilterType = xlSlicerCrossFilterShowItemsWithDataAtTop
    Select Case LCase$(sl.SlicerCache.SourceName)
        Case "shift"
            sl.Caption = T("CA XU~1EA4T PH~00C1T")
            sl.NumberOfColumns = 3
        Case "vehicle_type"
            sl.Caption = T("LO~1EA0I XE")
            sl.NumberOfColumns = 1
        Case "trip"
            sl.Caption = T("L~01AF~1EE2T CH~1EA0Y")
            sl.NumberOfColumns = 3
        Case "zone"
            sl.Caption = T("KHU V~1EF0C")
            sl.NumberOfColumns = 2
        Case "vehicle_id"
            sl.Caption = T("M~00C3 XE")
            sl.NumberOfColumns = 3
        Case "district"
            sl.Caption = T("QU~1EACN / HUY~1EC6N")
            sl.NumberOfColumns = 2
    End Select
    On Error GoTo 0
End Sub

Private Sub RemoveOldDispatchSlicers(ByVal targetSh As Worksheet)
    Dim sc As SlicerCache, sl As Slicer, i As Long
    For Each sc In ThisWorkbook.SlicerCaches
        For i = sc.Slicers.Count To 1 Step -1
            Set sl = sc.Slicers(i)
            If sl.Parent.Name = targetSh.Name And Left$(sl.Name, Len(SLICER_PREFIX)) = SLICER_PREFIX Then
                On Error Resume Next
                sl.Delete
                On Error GoTo 0
            End If
        Next i
    Next sc
End Sub

Private Function GetTargetSheet() As Worksheet
    Dim nm As Variant, sh As Worksheet
    For Each nm In Array("Dashboard", "Dispatch_Dashboard", "Dispatch_Board", "Dieu_Phoi")
        Set sh = GetSheet(CStr(nm))
        If Not sh Is Nothing Then
            Set GetTargetSheet = sh
            Exit Function
        End If
    Next nm
    Set GetTargetSheet = ActiveSheet
End Function

Private Function GetSheet(ByVal shName As String) As Worksheet
    On Error Resume Next
    Set GetSheet = ThisWorkbook.Worksheets(shName)
    On Error GoTo 0
End Function

Private Function HasField(ByVal pt As PivotTable, ByVal fieldName As String) As Boolean
    Dim pf As PivotField
    On Error Resume Next
    Set pf = pt.PivotFields(fieldName)
    HasField = Not (pf Is Nothing)
    On Error GoTo 0
End Function
