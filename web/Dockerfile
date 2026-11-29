# 前端镜像：多阶段构建
# 阶段 1 用 Node 构建静态文件，阶段 2 用 nginx 提供服务
# 最终镜像里没有 Node，只有 nginx + 静态文件，体积小很多

FROM node:22-alpine AS build

WORKDIR /app

# 国内 npm 源
RUN npm config set registry https://registry.npmmirror.com

# 先装依赖，利用层缓存
COPY package.json package-lock.json* ./
RUN npm install

COPY . .
RUN npm run build

# ---- 运行阶段 ----
FROM nginx:alpine

# 自定义配置：静态文件 + /chat 反向代理到后端
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80
