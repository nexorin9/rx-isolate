"""
Stats API Routes
采纳率统计相关 API 路由
"""
import logging
from fastapi import APIRouter, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from src.backend.stats import (
    init_database as stats_init_db,
    import_jsonl_to_sqlite,
    get_overall_stats,
    get_adoption_rate_by_department as stats_by_dept,
    get_adoption_rate_by_period as stats_by_period,
    get_adoption_rate_by_drug_type as stats_by_drug,
    get_adoption_rate_by_department,
    get_adoption_rate_by_period,
    get_suspicious_cases_list,
)

logger = logging.getLogger(__name__)
router = APIRouter()


class AdoptionRateResponse(BaseModel):
    """采纳率响应模型"""
    department: str
    total: int
    confirmed: int
    adoption_rate: float


class OverallStatsResponse(BaseModel):
    """总体统计响应模型"""
    total: int
    confirmed: int
    modified: int
    adoption_rate: float


@router.get("/adoption-rate")
async def get_adoption_rate(
    start_date: str = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: str = Query(None, description="结束日期 YYYY-MM-DD"),
):
    """
    获取全院采纳率汇总
    GET /stats/adoption-rate
    """
    try:
        # Initialize DB and import JSONL if needed
        stats_init_db()
        import_jsonl_to_sqlite()

        stats = get_overall_stats(start_date=start_date, end_date=end_date)
        return {
            "status": "ok",
            "data": {
                "total": stats["total"],
                "confirmed": stats["confirmed"],
                "modified": stats["modified"],
                "adoption_rate": stats["adoption_rate"]
            }
        }
    except Exception as e:
        logger.error(f"Failed to get adoption rate: {e}")
        return {"status": "error", "message": str(e)}


@router.get("/adoption-rate.json")
async def get_adoption_rate_json(
    start_date: str = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: str = Query(None, description="结束日期 YYYY-MM-DD"),
):
    """
    获取纯 JSON 格式的采纳率数据
    GET /stats/adoption-rate.json
    """
    try:
        # Initialize DB and import JSONL if needed
        stats_init_db()
        import_jsonl_to_sqlite()

        stats = get_overall_stats(start_date=start_date, end_date=end_date)
        return {
            "total": stats["total"],
            "confirmed": stats["confirmed"],
            "modified": stats["modified"],
            "adoption_rate": stats["adoption_rate"]
        }
    except Exception as e:
        logger.error(f"Failed to get adoption rate JSON: {e}")
        return {"total": 0, "confirmed": 0, "modified": 0, "adoption_rate": 0.0}


@router.get("/suspicious.json")
async def get_suspicious_cases_json(
    threshold: float = Query(3.0, description="时间差阈值（秒）"),
):
    """
    获取可疑案例列表 JSON
    GET /stats/suspicious.json
    """
    try:
        # Import JSONL to get fresh data
        stats_init_db()
        import_jsonl_to_sqlite()

        # Get suspicious cases from audit routes
        from src.api.routes import get_suspicious_cases as audit_get_suspicious
        result = await audit_get_suspicious()

        return {
            "suspicious_cases": result.get("suspicious_cases", []),
            "total": result.get("total", 0),
            "threshold_seconds": result.get("threshold_seconds", threshold)
        }
    except Exception as e:
        logger.error(f"Failed to get suspicious cases JSON: {e}")
        return {"suspicious_cases": [], "total": 0, "threshold_seconds": threshold}


@router.get("/adoption-rate/by-department")
async def get_adoption_rate_by_department(
    start_date: str = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: str = Query(None, description="结束日期 YYYY-MM-DD"),
):
    """
    获取按科室分组的采纳率
    GET /stats/adoption-rate/by-department
    """
    try:
        # Initialize DB and import JSONL if needed
        stats_init_db()
        import_jsonl_to_sqlite()

        results = stats_by_dept(start_date=start_date, end_date=end_date)
        return {
            "status": "ok",
            "data": results
        }
    except Exception as e:
        logger.error(f"Failed to get adoption rate by department: {e}")
        return {"status": "error", "message": str(e)}


@router.get("/adoption-rate/by-period")
async def get_adoption_rate_by_period(
    period: str = Query("day", description="时间周期: day, week, month"),
    start_date: str = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: str = Query(None, description="结束日期 YYYY-MM-DD"),
):
    """
    获取按时间段分组的采纳率
    GET /stats/adoption-rate/by-period?period=day|week|month
    """
    try:
        if period not in ("day", "week", "month"):
            period = "day"

        # Initialize DB and import JSONL if needed
        stats_init_db()
        import_jsonl_to_sqlite()

        results = stats_by_period(period, start_date=start_date, end_date=end_date)
        return {
            "status": "ok",
            "data": results
        }
    except Exception as e:
        logger.error(f"Failed to get adoption rate by period: {e}")
        return {"status": "error", "message": str(e)}


@router.get("/adoption-rate/by-drug-type")
async def get_adoption_rate_by_drug_type(
    start_date: str = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: str = Query(None, description="结束日期 YYYY-MM-DD"),
):
    """
    获取按药品类型分组的采纳率
    GET /stats/adoption-rate/by-drug-type
    """
    try:
        # Initialize DB and import JSONL if needed
        stats_init_db()
        import_jsonl_to_sqlite()

        results = stats_by_drug(start_date=start_date, end_date=end_date)
        return {
            "status": "ok",
            "data": results
        }
    except Exception as e:
        logger.error(f"Failed to get adoption rate by drug type: {e}")
        return {"status": "error", "message": str(e)}


@router.get("/report")
async def get_adoption_rate_report():
    """
    获取采纳率 HTML 可视化报表，支持导出给质控科和医保办
    GET /stats/report
    """
    try:
        # Initialize DB and import JSONL if needed
        stats_init_db()
        import_jsonl_to_sqlite()

        # Get overall stats
        overall = get_overall_stats()

        # Get department stats
        by_dept = stats_by_dept()

        # Get period stats (last 30 days)
        by_day = stats_by_period("day")

        # Get drug type stats
        by_drug = stats_by_drug()

        # Build HTML report with ECharts
        html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>处方AI采纳率统计报表</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; background: #f5f7fa; padding: 20px; }}
        .container {{ max-width: 1400px; margin: 0 auto; }}
        h1 {{ text-align: center; color: #2c3e50; margin-bottom: 10px; font-size: 28px; }}
        .subtitle {{ text-align: center; color: #7f8c8d; margin-bottom: 30px; font-size: 14px; }}
        .summary-cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin-bottom: 30px; }}
        .card {{ background: white; border-radius: 12px; padding: 24px; box-shadow: 0 2px 12px rgba(0,0,0,0.08); }}
        .card-title {{ color: #7f8c8d; font-size: 14px; margin-bottom: 8px; text-transform: uppercase; letter-spacing: 0.5px; }}
        .card-value {{ color: #2c3e50; font-size: 36px; font-weight: bold; }}
        .card-sub {{ color: #95a5a6; font-size: 13px; margin-top: 5px; }}
        .chart-row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 20px; }}
        .chart-box {{ background: white; border-radius: 12px; padding: 20px; box-shadow: 0 2px 12px rgba(0,0,0,0.08); }}
        .chart-title {{ font-size: 16px; color: #2c3e50; margin-bottom: 15px; font-weight: 600; border-left: 4px solid #3498db; padding-left: 12px; }}
        .chart {{ height: 350px; }}
        .full-chart {{ grid-column: 1 / -1; }}
        .full-chart .chart {{ height: 400px; }}
        .suspicious-table {{ background: white; border-radius: 12px; padding: 20px; box-shadow: 0 2px 12px rgba(0,0,0,0.08); margin-top: 20px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 15px; }}
        th {{ background: #f8f9fa; color: #2c3e50; font-weight: 600; text-align: left; padding: 12px 16px; border-bottom: 2px solid #e9ecef; }}
        td {{ padding: 12px 16px; border-bottom: 1px solid #e9ecef; color: #495057; }}
        tr:hover {{ background: #f8f9fa; }}
        .tag-suspicious {{ background: #fee; color: #c00; padding: 2px 8px; border-radius: 4px; font-size: 12px; font-weight: 500; }}
        .tag-ok {{ background: #efe; color: #060; padding: 2px 8px; border-radius: 4px; font-size: 12px; font-weight: 500; }}
        .export-btn {{ background: #3498db; color: white; border: none; padding: 10px 20px; border-radius: 6px; cursor: pointer; font-size: 14px; margin-top: 15px; }}
        .export-btn:hover {{ background: #2980b9; }}
        @media print {{ .no-print {{ display: none !important; }} body {{ background: white; padding: 0; }} .chart-box {{ box-shadow: none; break-inside: avoid; }} }}
    </style>
</head>
<body>
    <div class="container">
        <h1>处方AI「隔离舱」采纳率统计报表</h1>
        <p class="subtitle">统计周期：近30天 | 生成时间：{overall.get('timestamp', '实时')}</p>

        <div class="summary-cards">
            <div class="card">
                <div class="card-title">总处方数</div>
                <div class="card-value">{overall.get('total', 0)}</div>
                <div class="card-sub">全部采纳/修改记录</div>
            </div>
            <div class="card">
                <div class="card-title">采纳数</div>
                <div class="card-value" style="color: #27ae60;">{overall.get('confirmed', 0)}</div>
                <div class="card-sub">医师确认AI建议</div>
            </div>
            <div class="card">
                <div class="card-title">修改数</div>
                <div class="card-value" style="color: #e74c3c;">{overall.get('modified', 0)}</div>
                <div class="card-sub">医师主动修改</div>
            </div>
            <div class="card">
                <div class="card-title">采纳率</div>
                <div class="card-value" style="color: #3498db;">{overall.get('adoption_rate', 0):.1f}%</div>
                <div class="card-sub">整体采纳比例</div>
            </div>
        </div>

        <div class="chart-row">
            <div class="chart-box">
                <div class="chart-title">各科室采纳率</div>
                <div id="deptChart" class="chart"></div>
            </div>
            <div class="chart-box">
                <div class="chart-title">采纳率趋势（近30天）</div>
                <div id="trendChart" class="chart"></div>
            </div>
        </div>

        <div class="chart-row">
            <div class="chart-box">
                <div class="chart-title">药品类型采纳分布</div>
                <div id="drugChart" class="chart"></div>
            </div>
            <div class="chart-box">
                <div class="chart-title">采纳/修改对比</div>
                <div id="compareChart" class="chart"></div>
            </div>
        </div>

        <div class="chart-row">
            <div class="chart-box full-chart">
                <div class="chart-title">各科室处方量与采纳率详情</div>
                <div id="deptDetailChart" class="chart"></div>
            </div>
        </div>

        <button class="export-btn no-print" onclick="window.print()">打印报表 / 导出PDF</button>
    </div>

    <script>
        // Department chart
        var deptChart = echarts.init(document.getElementById('deptChart'));
        var deptOption = {{
            tooltip: {{ trigger: 'axis', axisPointer: {{ type: 'shadow' }} }},
            legend: {{ data: ['采纳', '修改'] }},
            grid: {{ left: '3%', right: '4%', bottom: '3%', containLabel: true }},
            xAxis: {{ type: 'category', data: [{", ".join(f"'{d['department']}'" for d in by_dept[:10])}] }},
            yAxis: {{ type: 'value', max: 100, axisLabel: {{ formatter: '{{value}}%' }} }},
            series: [
                {{ name: '采纳率', type: 'bar', data: [{", ".join(f"{d['adoption_rate']}" for d in by_dept[:10])}], itemStyle: {{ color: '#3498db' }} }},
            ]
        }};
        deptChart.setOption(deptOption);

        // Trend chart
        var trendChart = echarts.init(document.getElementById('trendChart'));
        var trendOption = {{
            tooltip: {{ trigger: 'axis' }},
            legend: {{ data: ['采纳率'] }},
            grid: {{ left: '3%', right: '4%', bottom: '3%', containLabel: true }},
            xAxis: {{ type: 'category', data: [{", ".join(f"'{d['period']}'" for d in by_day[-30:])}] }},
            yAxis: {{ type: 'value', max: 100, axisLabel: {{ formatter: '{{value}}%' }} }},
            series: [
                {{ name: '采纳率', type: 'line', smooth: true, data: [{", ".join(f"{d['adoption_rate']}" for d in by_day[-30:])}], itemStyle: {{ color: '#27ae60' }} }},
            ]
        }};
        trendChart.setOption(trendOption);

        // Drug type chart
        var drugChart = echarts.init(document.getElementById('drugChart'));
        var drugOption = {{
            tooltip: {{ trigger: 'item' }},
            series: [{{
                type: 'pie',
                radius: ['40%', '70%'],
                avoidLabelOverlap: false,
                itemStyle: {{ borderRadius: 10, borderColor: '#fff', borderWidth: 2 }},
                label: {{ show: true, formatter: '{{b}}: {{c}} ({{d}}%)' }},
                data: [{", ".join(f"{{name: '{d['drug_type']}', value: {d['total']}}}" for d in by_drug[:8])}]
            }}]
        }};
        drugChart.setOption(drugOption);

        // Compare chart
        var compareChart = echarts.init(document.getElementById('compareChart'));
        var compareOption = {{
            tooltip: {{ trigger: 'axis', axisPointer: {{ type: 'shadow' }} }},
            legend: {{ data: ['采纳', '修改'] }},
            grid: {{ left: '3%', right: '4%', bottom: '3%', containLabel: true }},
            xAxis: {{ type: 'category', data: ['全院'] }},
            yAxis: {{ type: 'value' }},
            series: [
                {{ name: '采纳', type: 'bar', data: [{overall.get('confirmed', 0)}], itemStyle: {{ color: '#27ae60' }} }},
                {{ name: '修改', type: 'bar', data: [{overall.get('modified', 0)}], itemStyle: {{ color: '#e74c3c' }} }}
            ]
        }};
        compareChart.setOption(compareOption);

        // Department detail chart
        var deptDetailChart = echarts.init(document.getElementById('deptDetailChart'));
        var deptDetailOption = {{
            tooltip: {{ trigger: 'axis', axisPointer: {{ type: 'shadow' }} }},
            legend: {{ data: ['总处方数', '采纳数', '修改数', '采纳率'] }},
            grid: {{ left: '3%', right: '4%', bottom: '3%', containLabel: true }},
            xAxis: {{ type: 'category', data: [{", ".join(f"'{d['department']}'" for d in by_dept)}] }},
            yAxis: [
                {{ type: 'value', name: '处方量' }},
                {{ type: 'value', name: '采纳率', max: 100, axisLabel: {{ formatter: '{{value}}%' }} }}
            ],
            series: [
                {{ name: '总处方数', type: 'bar', data: [{", ".join(f"{d['total']}" for d in by_dept)}], itemStyle: {{ color: '#95a5a6' }} }},
                {{ name: '采纳数', type: 'bar', data: [{", ".join(f"{d['confirmed']}" for d in by_dept)}], itemStyle: {{ color: '#27ae60' }} }},
                {{ name: '修改数', type: 'bar', data: [{", ".join(str(d['total'] - d['confirmed']) for d in by_dept)}], itemStyle: {{ color: '#e74c3c' }} }},
                {{ name: '采纳率', type: 'line', yAxisIndex: 1, data: [{", ".join(f"{d['adoption_rate']}" for d in by_dept)}], itemStyle: {{ color: '#3498db' }} }}
            ]
        }};
        deptDetailChart.setOption(deptDetailOption);

        // Responsive
        window.onresize = function() {{
            deptChart.resize();
            trendChart.resize();
            drugChart.resize();
            compareChart.resize();
            deptDetailChart.resize();
        }};
    </script>
</body>
</html>"""

        return HTMLResponse(content=html_content)
    except Exception as e:
        logger.error(f"Failed to generate adoption rate report: {e}")
        return HTMLResponse(content=f"<html><body><h1>报表生成失败</h1><p>{str(e)}</p></body></html>", status_code=500)