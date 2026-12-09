import { ONLINE_SHEET_PERMISSIONS } from "./online.permissions";

export const onlineTables = [
  {
    key: "amazon-automation",
    title: "全自动化",
    description:
      "亚马逊-全自动化：在商品准备就绪后，辅助运营完成亚马逊上架前的资料整理与准备工作。",
    templateFileName: "指数ERP_亚马逊全自动化商品批量导入模板.xlsm",
    sheets: [
      {
        key: "product-data",
        name: "导入记录",
        description:
          "查看每次亚马逊全自动化商品导入的时间、可导入数量及失败情况。",
        permission: ONLINE_SHEET_PERMISSIONS["product-data"],
        placement: "footer",
        showImportToolbar: true,
        columns: [
          { prop: "importedAt", label: "导入时间" },
          { prop: "fileName", label: "文件名" },
          { prop: "totalCount", label: "总行数", align: "right" },
          { prop: "importableCount", label: "可导入", align: "right" },
          {
            prop: "failedCount",
            label: "失败",
            align: "right",
            dangerWhenPositive: true,
          },
          { prop: "createdCount", label: "新增", align: "right" },
          { prop: "updatedCount", label: "更新", align: "right" },
          { prop: "operator", label: "操作人" },
          { prop: "batchNo", label: "批次号" },
        ],
        rows: [],
      },
      {
        key: "rpa-charts",
        name: "反馈数据看板",
        description:
          "查看每小时反馈快照、状态走势、占比和任务分布。",
        permission: ONLINE_SHEET_PERMISSIONS["rpa-charts"],
        placement: "footer",
        showImportToolbar: false,
        layout: "custom",
        pagination: false,
        columns: [],
        rows: [],
      },
      {
        key: "rpa-summary",
        name: "总表",
        description:
          "汇总每个商品的 RPA 开关、任务反馈和整行处理进度。",
        permission: ONLINE_SHEET_PERMISSIONS["rpa-summary"],
        placement: "footer",
        showImportToolbar: false,
        layout: "custom",
        columns: [],
        rows: [],
      },
      {
        key: "temp-sheet",
        name: "AI Listing 生成",
        description:
          "生成、比较并选择 AI Listing 的标题、五点描述和关键词。",
        permission: ONLINE_SHEET_PERMISSIONS["temp-sheet"],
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
        permission: ONLINE_SHEET_PERMISSIONS["upload-store"],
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
        permission: ONLINE_SHEET_PERMISSIONS["restock-test"],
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
        permission: ONLINE_SHEET_PERMISSIONS["ad-open"],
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
        permission: ONLINE_SHEET_PERMISSIONS["upload-video"],
        placement: "footer",
        showImportToolbar: false,
        layout: "custom",
        columns: [],
        rows: [],
      },
    ],
  },
];
