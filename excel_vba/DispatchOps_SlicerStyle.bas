Option Explicit

' DispatchOps_SlicerStyle - Mac & Windows safe Excel VBA to create and style modern Slicers.
' Public macros:
'   1. CreateStyledSlicers : Tao 4 slicer chuan (Shift, vehicle_type, Trip, Zone) + ap theme Teal + ket noi PivotTable.
'   2. StyleExistingSlicers : Chi ap theme Teal & lam dep tat ca slicer DANG CO tren sheet hien tai.
Private Const PIVOT_SHEET As String = "Dispatch_Pivot"
Private Const STYLE_NAME As String = "DispatchTeal"
Private Const FONT_NAME As String = "Arial"
Private Const PREFIX As String = "slc_Dispatch_"

Public Sub CreateStyledSlicers()
    Dim wb As Workbook, pSh As Worksheet, targetSh As Worksheet
    Dim pt As PivotTable, ptRoute As PivotTable, ptOrder As PivotTable
    Dim sStyle As String
    Dim xPos As Double, yPos As Double, wPt As Double, gapPt As Double
    Dim okCount As Long

    Set wb = ThisWorkbook
    Set pSh = GetSheet(PIVOT_SHEET)
    If pSh Is Nothing Then
        MsgBox TS("Kh~00F4ng t~00ECm th~1EA5y sheet ") & PIVOT_SHEET & ".", vbExclamation, "DispatchOps Slicer"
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
        MsgBox TS("Kh~00F4ng t~00ECm th~1EA5y PivotTable n~00E0o tr~00EAn ") & PIVOT_SHEET & ".", vbExclamation, "DispatchOps Slicer"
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
            yPos = AddNiceSlicer(wb, pSh, targetSh, ptRoute, "Shift", TS("CA XU~1EA4T PH~00C1T"), sStyle, xPos, yPos, wPt, 74, 3, True) + gapPt
            okCount = okCount + 1
        End If
        ' 2. vehicle_type (Loai xe) - 1 cot (3 dong sach se cho ten dai)
        If HasField(ptRoute, "vehicle_type") Then
            yPos = AddNiceSlicer(wb, pSh, targetSh, ptRoute, "vehicle_type", TS("LO~1EA0I XE"), sStyle, xPos, yPos, wPt, 118, 1, True) + gapPt
            okCount = okCount + 1
        End If
        ' 3. Trip (Luot chay) - 3 nut ngang
        If HasField(ptRoute, "Trip") Then
            yPos = AddNiceSlicer(wb, pSh, targetSh, ptRoute, "Trip", TS("L~01AF~1EE2T CH~1EA0Y"), sStyle, xPos, yPos, wPt, 74, 3, True) + gapPt
            okCount = okCount + 1
        End If
    End If

    ' 4. Zone (Khu vuc) - 2 nut ngang (tu nguon ga_routes_excel_ready)
    If Not ptOrder Is Nothing Then
        If HasField(ptOrder, "Zone") Then
            yPos = AddNiceSlicer(wb, pSh, targetSh, ptOrder, "Zone", TS("KHU V~1EF0C"), sStyle, xPos, yPos, wPt, 74, 2, False) + gapPt
            okCount = okCount + 1
        End If
    End If

    targetSh.Activate
    Application.ScreenUpdating = True
    MsgBox TS("~0110~00E3 t~1EA1o & trang tr~00ED ") & okCount & TS(" Slicer tr~00EAn sheet '") & targetSh.Name & "'!", vbInformation, "DispatchOps Slicer"
    Exit Sub

ErrHandler:
    Application.ScreenUpdating = True
    MsgBox TS("L~1ED7i khi t~1EA1o Slicer: ") & Err.Number & " - " & Err.Description, vbExclamation, "DispatchOps Slicer"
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
        MsgBox TS("Kh~00F4ng c~00F3 Slicer n~00E0o tr~00EAn sheet '") & targetSh.Name & TS("'. B~1EA1n c~00F3 th~1EC3 ch~1EA1y CreateStyledSlicers ~0111~1EC3 t~1EA1o m~1EDBi."), vbInformation, "DispatchOps Slicer"
    Else
        MsgBox TS("~0110~00E3 l~00E0m ~0111~1EB9p ") & cnt & TS(" Slicer tr~00EAn sheet '") & targetSh.Name & "'!", vbInformation, "DispatchOps Slicer"
    End If
    Exit Sub

ErrHandler:
    Application.ScreenUpdating = True
    MsgBox TS("L~1ED7i khi trang tr~00ED Slicer: ") & Err.Number & " - " & Err.Description, vbExclamation, "DispatchOps Slicer"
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
        .Font.Name = FONT_NAME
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
    slcName = PREFIX & fieldName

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
            sl.Caption = TS("CA XU~1EA4T PH~00C1T")
            sl.NumberOfColumns = 3
        Case "vehicle_type"
            sl.Caption = TS("LO~1EA0I XE")
            sl.NumberOfColumns = 1
        Case "trip"
            sl.Caption = TS("L~01AF~1EE2T CH~1EA0Y")
            sl.NumberOfColumns = 3
        Case "zone"
            sl.Caption = TS("KHU V~1EF0C")
            sl.NumberOfColumns = 2
        Case "vehicle_id"
            sl.Caption = TS("M~00C3 XE")
            sl.NumberOfColumns = 3
        Case "district"
            sl.Caption = TS("QU~1EACN / HUY~1EC6N")
            sl.NumberOfColumns = 2
    End Select
    On Error GoTo 0
End Sub

Private Sub RemoveOldDispatchSlicers(ByVal targetSh As Worksheet)
    Dim sc As SlicerCache, sl As Slicer, i As Long
    For Each sc In ThisWorkbook.SlicerCaches
        For i = sc.Slicers.Count To 1 Step -1
            Set sl = sc.Slicers(i)
            If sl.Parent.Name = targetSh.Name And Left$(sl.Name, Len(PREFIX)) = PREFIX Then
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

' Decode BMP ~XXXX escapes so the .bas file stays pure ASCII on Mac & Windows.
Private Function TS(ByVal s As String) As String
    Dim i As Long
    i = InStr(s, "~")
    Do While i > 0
        s = Left$(s, i - 1) & ChrW$(CLng("&H" & Mid$(s, i + 1, 4))) & Mid$(s, i + 5)
        i = InStr(i + 1, s, "~")
    Loop
    TS = s
End Function
