import axios from "axios";
import type { ApiResponse } from "@/types/finance";

const client = axios.create({
  baseURL: "/api",
  timeout: 120000,
});

client.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const msg =
      error.response?.data?.error || error.message || "网络请求失败";
    return Promise.reject(new Error(msg));
  }
);

export async function apiGet<T>(
  url: string,
  params?: Record<string, unknown>
): Promise<T> {
  const res = (await client.get(url, { params })) as unknown as ApiResponse<T>;
  if (res.ok && res.data !== undefined) return res.data;
  throw new Error(res.error || "请求失败");
}

export async function apiPost<T>(
  url: string,
  data?: Record<string, unknown> | FormData
): Promise<T> {
  const isFormData = data instanceof FormData;
  const res = (await client.post(url, data, isFormData ? {
    headers: { "Content-Type": "multipart/form-data" },
  } : {})) as unknown as ApiResponse<T>;
  if (res.ok && res.data !== undefined) return res.data;
  throw new Error(res.error || "请求失败");
}

export async function apiPut<T>(
  url: string,
  data?: Record<string, unknown>
): Promise<T> {
  const res = (await client.put(url, data)) as unknown as ApiResponse<T>;
  if (res.ok && res.data !== undefined) return res.data;
  throw new Error(res.error || "请求失败");
}

export async function apiDelete<T>(url: string): Promise<T> {
  const res = (await client.delete(url)) as unknown as ApiResponse<T>;
  if (res.ok && res.data !== undefined) return res.data;
  throw new Error(res.error || "请求失败");
}
