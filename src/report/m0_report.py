"""
M0基线报告生成模块

生成Word格式和Excel表格格式的M0分析报告
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional
from dateutil.relativedelta import relativedelta

import pandas as pd
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

from ..config import get_settings


class M0ReportGenerator:
    """M0基线报告生成器"""
    
    def __init__(self, settings=None):
        self.settings = settings or get_settings()
        self.font_name = self.settings.report.font_name
        self.font_name_en = self.settings.report.font_name_en
    
    def _set_run_font(self, run, size: int = 10, bold: bool = False, color: RGBColor = None):
        """设置run字体"""
        run.font.name = self.font_name_en
        run._element.rPr.rFonts.set(qn('w:eastAsia'), self.font_name)
        run.font.size = Pt(size)
        run.bold = bold
        if color:
            run.font.color.rgb = color
    
    def _set_cell_shading(self, cell, color: str):
        """设置单元格背景色"""
        shading = OxmlElement('w:shd')
        shading.set(qn('w:fill'), color)
        cell._tc.get_or_add_tcPr().append(shading)
    
    def _add_heading(self, doc: Document, text: str, level: int = 1):
        """添加标题"""
        heading = doc.add_heading(text, level=level)
        heading.alignment = WD_ALIGN_PARAGRAPH.LEFT
        for run in heading.runs:
            run.font.name = self.font_name_en
            run._element.rPr.rFonts.set(qn('w:eastAsia'), self.font_name)
        return heading
    
    def _add_key_value_table(self, doc: Document, data: List[tuple], 
                              header_color: str = "E6F3FF", highlight_keys: List[str] = None):
        """添加键值对表格"""
        if highlight_keys is None:
            highlight_keys = []
        
        table = doc.add_table(rows=len(data), cols=2)
        table.style = 'Table Grid'
        
        for i, (label, value) in enumerate(data):
            cell0 = table.rows[i].cells[0]
            cell0.text = label
            for run in cell0.paragraphs[0].runs:
                self._set_run_font(run, size=10, bold=True)
            self._set_cell_shading(cell0, header_color)
            cell0.width = Cm(4)
            
            cell1 = table.rows[i].cells[1]
            cell1.text = str(value) if value else "-"
            
            is_highlight = label in highlight_keys and value and value != "-" and value != "无法确定"
            for run in cell1.paragraphs[0].runs:
                if is_highlight:
                    self._set_run_font(run, size=10, bold=True, color=RGBColor(0, 100, 0))
                else:
                    self._set_run_font(run, size=10)
            
            if is_highlight:
                self._set_cell_shading(cell1, "E8F5E9")
        
        return table
    
    def _create_highlight_box(self, doc: Document, title: str, content: str,
                               bg_color: str = "FFF8E1", border_color: str = "FF9800"):
        """创建高亮信息框"""
        table = doc.add_table(rows=1, cols=1)
        table.style = 'Table Grid'
        
        cell = table.rows[0].cells[0]
        
        tc = cell._tc
        tcPr = tc.get_or_add_tcPr()
        tcBorders = OxmlElement('w:tcBorders')
        for border_name in ['top', 'left', 'bottom', 'right']:
            border = OxmlElement(f'w:{border_name}')
            border.set(qn('w:val'), 'single')
            border.set(qn('w:sz'), '12')
            border.set(qn('w:color'), border_color)
            tcBorders.append(border)
        tcPr.append(tcBorders)
        
        self._set_cell_shading(cell, bg_color)
        
        p = cell.paragraphs[0]
        run = p.add_run(f"【{title}】\n")
        self._set_run_font(run, size=10, bold=True, color=RGBColor(200, 100, 0))
        
        run2 = p.add_run(content)
        self._set_run_font(run2, size=10)
    
    def _add_visit_timeline_table(self, doc: Document, visits: List[Dict]):
        """添加就诊时间线表格"""
        if not visits:
            p = doc.add_paragraph("暂无就诊记录")
            return
        
        headers = ["就诊日期", "主要药物", "用药次数", "骨标检查", "骨密度", "辅助药物"]
        
        table = doc.add_table(rows=len(visits) + 1, cols=len(headers))
        table.style = 'Table Grid'
        
        for i, header in enumerate(headers):
            cell = table.rows[0].cells[i]
            cell.text = header
            for run in cell.paragraphs[0].runs:
                self._set_run_font(run, size=9, bold=True, color=RGBColor(255, 255, 255))
            self._set_cell_shading(cell, "4472C4")
        
        for row_idx, visit in enumerate(visits, 1):
            row = table.rows[row_idx]
            ext = visit.get('extracted', {})
            
            row.cells[0].text = visit.get('就诊日期', '-')
            
            main_drug = ext.get('主要药物', {})
            if main_drug.get('是否有主要药物'):
                row.cells[1].text = main_drug.get('药物名称', '-')
                self._set_cell_shading(row.cells[1], "E8F5E9")
            else:
                row.cells[1].text = "-"
            
            drug_count = main_drug.get('用药次数', '-')
            is_new = main_drug.get('是否本次新开', False)
            if drug_count and drug_count != "无":
                count_text = drug_count
                if is_new:
                    count_text += " [新开]"
                row.cells[2].text = count_text
                if is_new:
                    self._set_cell_shading(row.cells[2], "FFECB3")
            else:
                row.cells[2].text = "-"
            
            check_info = ext.get('检查信息', {})
            if check_info.get('是否开具骨标检查'):
                row.cells[3].text = "是"
                self._set_cell_shading(row.cells[3], "E3F2FD")
            else:
                row.cells[3].text = "-"
            
            bmd = check_info.get('骨密度值', {})
            if check_info.get('是否有骨密度结果') and bmd:
                t_val = bmd.get('T值', bmd.get('BMD', '-'))
                row.cells[4].text = str(t_val)
            else:
                row.cells[4].text = "-"
            
            # 辅助药物 - 显示药名和用法
            aux_drugs = ext.get('辅助药物', [])
            if aux_drugs:
                drug_info_list = []
                for d in aux_drugs:
                    if isinstance(d, dict):
                        drug_name = d.get('药名', '')
                        drug_usage = d.get('用法', '')
                        if drug_name:
                            if drug_usage:
                                drug_info_list.append(f"{drug_name}({drug_usage})")
                            else:
                                drug_info_list.append(drug_name)
                # 最多显示3个，用换行分隔
                if len(drug_info_list) > 3:
                    row.cells[5].text = "\n".join(drug_info_list[:3]) + "\n..."
                else:
                    row.cells[5].text = "\n".join(drug_info_list) if drug_info_list else "-"
            else:
                row.cells[5].text = "-"
            
            for cell in row.cells:
                for para in cell.paragraphs:
                    for run in para.runs:
                        self._set_run_font(run, size=8)
        
        return table
    
    def _add_diagnosis_summary(self, doc: Document, visits: List[Dict]):
        """添加诊断和合并疾病汇总"""
        all_diagnoses = set()
        all_comorbidities = set()
        
        for visit in visits:
            ext = visit.get('extracted', {})
            
            # 诊断
            diagnoses = ext.get('诊断', [])
            for d in diagnoses:
                if d:
                    all_diagnoses.add(d)
            
            # 合并疾病
            comorbidities = ext.get('合并疾病', [])
            for c in comorbidities:
                if c:
                    all_comorbidities.add(c)
        
        # 诊断
        if all_diagnoses:
            p = doc.add_paragraph()
            run = p.add_run("诊断：")
            self._set_run_font(run, size=10, bold=True)
            run2 = p.add_run("、".join(sorted(all_diagnoses)))
            self._set_run_font(run2, size=10)
        
        # 合并疾病
        if all_comorbidities:
            p = doc.add_paragraph()
            run = p.add_run("合并疾病：")
            self._set_run_font(run, size=10, bold=True)
            run2 = p.add_run("、".join(sorted(all_comorbidities)))
            self._set_run_font(run2, size=10)
    
    def _add_symptoms_summary(self, doc: Document, visits: List[Dict]):
        """添加症状汇总"""
        symptoms_found = []
        
        for visit in visits:
            ext = visit.get('extracted', {})
            symptoms = ext.get('症状体征', {})
            
            # 骨折
            fracture = symptoms.get('骨折', {})
            if fracture.get('是否存在'):
                site = fracture.get('部位', '')
                time = fracture.get('时间', '')
                symptoms_found.append(f"骨折: {site} ({time})" if time else f"骨折: {site}")
            
            # 疼痛
            pain = symptoms.get('疼痛', {})
            if pain.get('是否存在'):
                site = pain.get('部位', '')
                symptoms_found.append(f"疼痛: {site}")
            
            # 身高变矮
            height = symptoms.get('身高变矮', {})
            if height.get('是否存在'):
                change = height.get('变化量', '')
                symptoms_found.append(f"身高变矮: {change}")
            
            # 驼背
            kyphosis = symptoms.get('驼背', {})
            if kyphosis.get('是否存在'):
                symptoms_found.append("驼背")
        
        if symptoms_found:
            # 去重
            unique_symptoms = list(dict.fromkeys(symptoms_found))
            p = doc.add_paragraph()
            run = p.add_run("骨质疏松相关症状：")
            self._set_run_font(run, size=10, bold=True)
            run2 = p.add_run("、".join(unique_symptoms))
            self._set_run_font(run2, size=10)
        else:
            p = doc.add_paragraph()
            run = p.add_run("骨质疏松相关症状：")
            self._set_run_font(run, size=10, bold=True)
            run2 = p.add_run("无骨折、驼背、身高变矮等记录")
            self._set_run_font(run2, size=10)
    
    def generate_patient_report(self, patient_data: Dict) -> Document:
        """生成单个患者的M0报告"""
        doc = Document()
        
        for section in doc.sections:
            section.top_margin = Cm(2)
            section.bottom_margin = Cm(2)
            section.left_margin = Cm(2)
            section.right_margin = Cm(2)
        
        patient_id = patient_data.get('patient_id', '未知')
        patient_name = patient_data.get('patient_name', '未知')
        visit_count = patient_data.get('visit_count', 0)
        m0_result = patient_data.get('m0_result', {})
        extraction_results = patient_data.get('extraction_results', [])
        
        # 标题
        title = doc.add_heading('M0基线确定报告', 0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in title.runs:
            run.font.name = self.font_name_en
            run._element.rPr.rFonts.set(qn('w:eastAsia'), self.font_name)
        
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}")
        self._set_run_font(run, size=9, color=RGBColor(128, 128, 128))
        
        doc.add_paragraph()
        
        # 核心结论
        self._add_heading(doc, "一、核心结论", level=1)
        
        if m0_result.get('success'):
            analysis = m0_result.get('analysis', {})
            
            patient_type = analysis.get('患者类型', {})
            first_drug = analysis.get('首次用药时间', {})
            m0_baseline = analysis.get('M0基线', {})
            
            core_data = [
                ("患者ID", patient_id),
                ("患者姓名", patient_name),
                ("就诊次数", f"{visit_count}次"),
                ("患者类型", patient_type.get('类型', '未知')),
                ("首次用药时间", first_drug.get('日期', '无法确定')),
                ("首次用药确定性", first_drug.get('确定性', '-')),
                ("首次用药药物", first_drug.get('药物', '-')),
                ("M0基线日期", m0_baseline.get('日期', '无法确定')),
                ("M0基线类型", m0_baseline.get('类型', '-')),
            ]
            
            self._add_key_value_table(
                doc, core_data, 
                highlight_keys=["首次用药时间", "M0基线日期", "首次用药药物"]
            )
            
            first_drug_evidence = first_drug.get('证据', '')
            if first_drug_evidence:
                doc.add_paragraph()
                self._create_highlight_box(
                    doc, 
                    "首次用药判断依据", 
                    f"推断方法: {first_drug.get('推断方法', '-')}\n证据: {first_drug_evidence}"
                )
        else:
            p = doc.add_paragraph()
            run = p.add_run("分析失败: " + m0_result.get('error', '未知错误'))
            self._set_run_font(run, size=10, color=RGBColor(200, 0, 0))
        
        doc.add_paragraph()
        
        # 就诊时间线
        self._add_heading(doc, "二、就诊用药时间线", level=1)
        
        successful_visits = [v for v in extraction_results if v.get('success')]
        self._add_visit_timeline_table(doc, successful_visits)
        
        doc.add_paragraph()
        
        # 诊断与临床信息
        self._add_heading(doc, "三、诊断与临床信息", level=1)
        
        self._add_diagnosis_summary(doc, successful_visits)
        self._add_symptoms_summary(doc, successful_visits)
        
        # 页脚
        doc.add_paragraph()
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run("— — —")
        self._set_run_font(run, size=10, color=RGBColor(180, 180, 180))
        
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run("M0基线确定系统 v1.0 自动生成")
        self._set_run_font(run, size=9, color=RGBColor(128, 128, 128))
        
        return doc
    
    def generate_summary_table(self, results: List[Dict]) -> Document:
        """生成汇总表格"""
        doc = Document()
        
        for section in doc.sections:
            section.orientation = 1
            section.page_width = Cm(29.7)
            section.page_height = Cm(21)
            section.left_margin = Cm(1.5)
            section.right_margin = Cm(1.5)
        
        title = doc.add_heading('M0基线确定结果汇总', 0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in title.runs:
            run.font.name = self.font_name_en
            run._element.rPr.rFonts.set(qn('w:eastAsia'), self.font_name)
        
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')} | 患者数：{len(results)}")
        self._set_run_font(run, size=10, color=RGBColor(128, 128, 128))
        
        doc.add_paragraph()
        
        headers = ["序号", "患者ID", "姓名", "就诊次数", "患者类型", "首次用药时间", 
                   "确定性", "主要药物", "M0基线", "M0类型"]
        
        table = doc.add_table(rows=len(results) + 1, cols=len(headers))
        table.style = 'Table Grid'
        
        for i, header in enumerate(headers):
            cell = table.rows[0].cells[i]
            cell.text = header
            for run in cell.paragraphs[0].runs:
                self._set_run_font(run, size=9, bold=True, color=RGBColor(255, 255, 255))
            self._set_cell_shading(cell, "4472C4")
        
        for row_idx, patient in enumerate(results, 1):
            row = table.rows[row_idx]
            m0 = patient.get('m0_result', {})
            
            if m0.get('success'):
                analysis = m0.get('analysis', {})
                patient_type = analysis.get('患者类型', {})
                first_drug = analysis.get('首次用药时间', {})
                m0_baseline = analysis.get('M0基线', {})
                treatment = analysis.get('治疗方案', {})
                
                row.cells[0].text = str(row_idx)
                row.cells[1].text = patient.get('patient_id', '-')
                row.cells[2].text = patient.get('patient_name', '-')
                row.cells[3].text = str(patient.get('visit_count', 0))
                row.cells[4].text = patient_type.get('类型', '-')
                row.cells[5].text = first_drug.get('日期', '-')
                row.cells[6].text = first_drug.get('确定性', '-')
                row.cells[7].text = first_drug.get('药物', treatment.get('主要药物', '-'))
                row.cells[8].text = m0_baseline.get('日期', '-')
                row.cells[9].text = m0_baseline.get('类型', '-')
                
                if first_drug.get('确定性') == '明确':
                    self._set_cell_shading(row.cells[5], "E8F5E9")
                    self._set_cell_shading(row.cells[6], "E8F5E9")
                elif first_drug.get('确定性') == '推断':
                    self._set_cell_shading(row.cells[5], "FFF8E1")
                    self._set_cell_shading(row.cells[6], "FFF8E1")
            else:
                row.cells[0].text = str(row_idx)
                row.cells[1].text = patient.get('patient_id', '-')
                row.cells[2].text = patient.get('patient_name', '-')
                row.cells[3].text = str(patient.get('visit_count', 0))
                row.cells[4].text = "分析失败"
                for j in range(5, 10):
                    row.cells[j].text = "-"
                self._set_cell_shading(row.cells[4], "FFEBEE")
            
            for cell in row.cells:
                for run in cell.paragraphs[0].runs:
                    self._set_run_font(run, size=9)
        
        return doc
    
    def generate_excel_report(
        self,
        results: List[Dict],
        original_data_path: Optional[Path] = None,
        output_dir: Optional[Path] = None
    ) -> Path:
        """
        生成Excel表格格式报告（增量更新模式）
        
        将M0分析结果合并回原始数据格式，并添加分析结果列。
        如果文件已存在，会基于登记号进行增量更新：
        - 已存在的患者：删除旧数据，替换为新数据
        - 新患者：追加到表格中
        
        Args:
            results: 分析结果列表
            original_data_path: 原始数据文件路径
            output_dir: 输出目录
        
        Returns:
            生成的Excel文件路径
        """
        if output_dir is None:
            output_dir = self.settings.data.output_dir / 'm0_reports'
        
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # 固定的输出文件名（不带时间戳）
        output_file = output_dir / 'M0分析结果表.xlsx'
        
        # 加载原始数据
        if original_data_path is None:
            original_data_path = self.settings.data.processed_data_dir / f"{self.settings.data.merged_file}.xlsx"
        
        print(f"加载原始数据: {original_data_path}")
        df_original = pd.read_excel(original_data_path)
        
        # 确保登记号是字符串格式
        df_original['登记号'] = df_original['登记号'].astype(str).str.zfill(8)
        df_original['就诊时间'] = pd.to_datetime(df_original['就诊时间']).dt.strftime('%Y-%m-%d')
        
        # 构建分析结果索引 (patient_id -> analysis)
        analysis_map = {}
        for patient in results:
            patient_id = str(patient.get('patient_id', '')).zfill(8)
            analysis_map[patient_id] = patient
        
        new_patient_ids = set(analysis_map.keys())
        print(f"本次分析患者数: {len(analysis_map)}")
        
        # 筛选本次分析的患者数据
        df_new_analyzed = df_original[df_original['登记号'].isin(new_patient_ids)].copy()
        
        print(f"本次匹配记录数: {len(df_new_analyzed)}")
        
        # 定义分析结果列
        analysis_cols = ['就诊次数', '患者类型', '首次用药时间', '确定性', '主要药物', 'M0基线', 'M0类型', '访次', '随诊时间']
        
        # 添加新列
        for col in analysis_cols:
            df_new_analyzed[col] = ''
        
        # 填充分析结果
        for idx, row in df_new_analyzed.iterrows():
            patient_id = row['登记号']
            patient_data = analysis_map.get(patient_id)
            
            if patient_data:
                m0_result = patient_data.get('m0_result', {})
                
                # 基本信息
                df_new_analyzed.at[idx, '就诊次数'] = patient_data.get('visit_count', '')
                
                if m0_result.get('success'):
                    analysis = m0_result.get('analysis', {})
                    
                    # 患者类型
                    patient_type = analysis.get('患者类型', {})
                    df_new_analyzed.at[idx, '患者类型'] = patient_type.get('类型', '')
                    
                    # 首次用药时间
                    first_drug = analysis.get('首次用药时间', {})
                    df_new_analyzed.at[idx, '首次用药时间'] = first_drug.get('日期', '')
                    df_new_analyzed.at[idx, '确定性'] = first_drug.get('确定性', '')
                    df_new_analyzed.at[idx, '主要药物'] = first_drug.get('药物', '')
                    
                    # M0基线
                    m0_baseline = analysis.get('M0基线', {})
                    m0_date = m0_baseline.get('日期', '')
                    m0_type = m0_baseline.get('类型', '')
                    df_new_analyzed.at[idx, 'M0基线'] = m0_date
                    df_new_analyzed.at[idx, 'M0类型'] = m0_type
                    
                    # 如果有确定的M0基线，计算访次和随诊时间
                    if m0_date and m0_date != '无法确定':
                        visit_seq, follow_time = self._calculate_visit_sequence(
                            row['就诊时间'], m0_date
                        )
                        df_new_analyzed.at[idx, '访次'] = visit_seq
                        df_new_analyzed.at[idx, '随诊时间'] = follow_time
        
        # 按照原始列顺序排列，然后添加新列
        original_cols = list(df_original.columns)
        
        # 如果原始数据已有这些列，先移除
        for col in analysis_cols:
            if col in original_cols:
                original_cols.remove(col)
        
        final_cols = original_cols + analysis_cols
        
        # 确保所有列都存在
        for col in final_cols:
            if col not in df_new_analyzed.columns:
                df_new_analyzed[col] = ''
        
        df_new_analyzed = df_new_analyzed[final_cols]
        
        # 检查是否存在已有的分析结果表，进行增量合并
        if output_file.exists():
            print(f"发现已有分析结果表，进行增量更新...")
            df_existing = pd.read_excel(output_file)
            df_existing['登记号'] = df_existing['登记号'].astype(str).str.zfill(8)
            
            # 统计已有数据
            existing_patient_ids = set(df_existing['登记号'].unique())
            
            # 找出需要更新的患者（本次分析中已存在于旧表的）
            update_patient_ids = new_patient_ids & existing_patient_ids
            # 找出新增的患者（本次分析中不在旧表的）
            add_patient_ids = new_patient_ids - existing_patient_ids
            # 找出保留的患者（旧表中不在本次分析的）
            keep_patient_ids = existing_patient_ids - new_patient_ids
            
            print(f"  - 已有患者数: {len(existing_patient_ids)}")
            print(f"  - 更新患者数: {len(update_patient_ids)}")
            print(f"  - 新增患者数: {len(add_patient_ids)}")
            print(f"  - 保留患者数: {len(keep_patient_ids)}")
            
            # 保留旧表中不在本次分析的患者数据
            df_keep = df_existing[df_existing['登记号'].isin(keep_patient_ids)].copy()
            
            # 确保列一致
            for col in final_cols:
                if col not in df_keep.columns:
                    df_keep[col] = ''
            
            df_keep = df_keep[final_cols]
            
            # 合并：保留的旧数据 + 本次新分析的数据
            df_final = pd.concat([df_keep, df_new_analyzed], ignore_index=True)
            
            total_patients = len(df_final['登记号'].unique())
        else:
            print("创建新的分析结果表...")
            df_final = df_new_analyzed
            total_patients = len(new_patient_ids)
        
        # 排序：按登记号、就诊时间
        df_final = df_final.sort_values(['登记号', '就诊时间'])
        
        # 确保登记号保持8位格式
        df_final['登记号'] = df_final['登记号'].astype(str).str.zfill(8)
        
        # 保存Excel
        with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
            df_final.to_excel(writer, index=False, sheet_name='M0分析结果')
            
            # 获取工作表
            ws = writer.sheets['M0分析结果']
            
            # 找到登记号列的索引
            header_row = list(df_final.columns)
            if '登记号' in header_row:
                col_idx = header_row.index('登记号') + 1
                
                # 设置登记号列为文本格式
                from openpyxl.styles import numbers
                for row in range(2, len(df_final) + 2):
                    cell = ws.cell(row=row, column=col_idx)
                    cell.number_format = '@'
        
        print(f"✓ Excel报告已保存: {output_file}")
        print(f"  - 总患者数: {total_patients}")
        print(f"  - 总记录数: {len(df_final)}")
        
        return output_file
    
    def _calculate_visit_sequence(self, visit_date: str, m0_date: str) -> tuple:
        """
        计算访次和随诊时间
        
        Args:
            visit_date: 就诊日期 (YYYY-MM-DD)
            m0_date: M0基线日期 (YYYY-MM-DD)
        
        Returns:
            (访次, 随诊时间) 元组
        """
        try:
            visit_dt = pd.to_datetime(visit_date)
            m0_dt = pd.to_datetime(m0_date)
            
            # 计算月数差异
            delta = relativedelta(visit_dt, m0_dt)
            total_months = delta.years * 12 + delta.months
            
            # 如果天数大于15，向上取整月
            if delta.days > 15:
                total_months += 1
            
            # 如果是负数，说明就诊在M0之前
            if total_months < 0:
                return '', ''
            
            # 访次格式: M0, M1, M3, M6, M12...
            visit_seq = f'M{total_months}'
            
            # 随诊时间: 相对于M0的时间描述
            if total_months == 0:
                follow_time = 'M0基线'
            elif total_months == 1:
                follow_time = '1个月'
            elif total_months < 12:
                follow_time = f'{total_months}个月'
            else:
                years = total_months // 12
                months = total_months % 12
                if months == 0:
                    follow_time = f'{years}年'
                else:
                    follow_time = f'{years}年{months}个月'
            
            return visit_seq, follow_time
            
        except Exception:
            return '', ''
    
    def generate_reports(
        self, 
        results: List[Dict], 
        output_dir: Optional[Path] = None,
        generate_excel: bool = True
    ) -> List[Path]:
        """
        批量生成报告
        
        Args:
            results: 分析结果列表
            output_dir: 输出目录
            generate_excel: 是否生成Excel表格
        
        Returns:
            生成的文件路径列表
        """
        if output_dir is None:
            output_dir = self.settings.data.output_dir / 'm0_reports'
        
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        print(f"\n生成 {len(results)} 份M0报告...")
        
        generated_files = []
        
        # 个人报告
        for i, patient in enumerate(results, 1):
            patient_id = patient.get('patient_id', 'unknown')
            patient_name = patient.get('patient_name', 'unknown')
            
            print(f"  [{i}/{len(results)}] {patient_name}")
            
            doc = self.generate_patient_report(patient)
            
            output_file = output_dir / f"M0报告_{patient_id}_{patient_name}.docx"
            doc.save(str(output_file))
            generated_files.append(output_file)
        
        # 汇总表(Word)
        print("  生成Word汇总表...")
        summary_doc = self.generate_summary_table(results)
        summary_file = output_dir / f"M0基线汇总_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"
        summary_doc.save(str(summary_file))
        generated_files.append(summary_file)
        
        # Excel表格
        if generate_excel:
            print("  生成Excel表格...")
            excel_file = self.generate_excel_report(results, output_dir=output_dir)
            generated_files.append(excel_file)
        
        print(f"\n✓ 已生成 {len(generated_files)} 份报告")
        print(f"✓ 保存位置: {output_dir}")
        
        return generated_files

