/** 消息类型定义。 */

export type Role = "user" | "assistant";

export interface Message {
  id: string;
  role: Role;
  content: string;
  /** 自检结论：supported / skipped / unsupported / uncertain */
  verdict?: string;
  /** 流式生成中 */
  streaming?: boolean;
}
