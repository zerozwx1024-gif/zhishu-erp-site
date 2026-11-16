import templateUrl from "@/assets/zhishu_erp_amazon_full_automation_import_template.xlsm?url";

export const onlineTables = [
  {
    key: "amazon-automation",
    title: "全自动化",
    description:
      "亚马逊-全自动化：在商品准备就绪后，辅助运营完成亚马逊上架前的资料整理与准备工作。",
    templateUrl,
    templateFileName: "指数ERP_亚马逊全自动化商品批量导入模板.xlsm",
    sheets: [
      {
        key: "product-data",
        name: "导入记录",
        description:
          "查看每次亚马逊全自动化商品导入的时间、可导入数量及失败情况。",
        placement: "footer",
        showImportToolbar: true,
        columns: [
          { prop: "importedAt", label: "导入时间" },
          { prop: "fileName", label: "文件名" },
          { prop: "totalCount", label: "总行数", align: "right" },
          { prop: "importableCount", label: "可导入", align: "right" },
          { prop: "failedCount", label: "失败", align: "right" },
          { prop: "createdCount", label: "新增", align: "right" },
          { prop: "updatedCount", label: "更新", align: "right" },
          { prop: "operator", label: "操作人" },
          { prop: "batchNo", label: "批次号" },
        ],
        rows: [],
      },
      {
        key: "rpa-summary",
        name: "总表",
        description:
          "汇总每个商品的 RPA 开关、任务反馈和整行处理进度。",
        placement: "footer",
        showImportToolbar: false,
        layout: "custom",
        columns: [],
        rows: [],
      },
      {
        key: "rpa-charts",
        name: "反馈图表",
        description:
          "查看每小时反馈快照、状态走势、占比和任务分布。",
        placement: "footer",
        showImportToolbar: false,
        layout: "custom",
        pagination: false,
        columns: [],
        rows: [],
      },
      {
        key: "import-errors",
        name: "异常数据",
        placement: "dialog",
        columns: [
          { prop: "rowNumber", label: "行号", align: "center" },
          { prop: "msku", label: "新MSKU" },
          { prop: "store", label: "店铺" },
          { prop: "field", label: "错误字段" },
          { prop: "message", label: "错误原因" },
        ],
        rows: [],
      },
      {
        key: "temp-sheet",
        name: "AI Listing 生成",
        description:
          "生成、比较并选择 AI Listing 的标题、五点描述和关键词。",
        placement: "footer",
        showImportToolbar: false,
        layout: "custom",
        columns: [],
        rows: [],
      },
      {
        key: "upload-store",
        name: "上传店铺",
        description:
          "查看商品上传条件、上传结果和店铺处理状态。",
        placement: "footer",
        showImportToolbar: false,
        layout: "custom",
        columns: [],
        rows: [],
      },
      {
        key: "restock-test",
        name: "发补货测试",
        description:
          "跟踪发补货测试条件、ASIN、FNSKU 和测试结果。",
        placement: "footer",
        showImportToolbar: false,
        layout: "custom",
        columns: [],
        rows: [],
      },
      {
        key: "ad-open",
        name: "开广告",
        description:
          "管理广告创建开关，并跟踪广告反馈和失败原因。",
        placement: "footer",
        showImportToolbar: false,
        layout: "custom",
        columns: [],
        rows: [],
      },
      {
        key: "upload-video",
        name: "上传视频",
        description:
          "查看商品视频来源、发补货结果和上传视频自动开启条件。",
        placement: "footer",
        showImportToolbar: false,
        layout: "custom",
        columns: [],
        rows: [],
      },
    ],
  },
];
