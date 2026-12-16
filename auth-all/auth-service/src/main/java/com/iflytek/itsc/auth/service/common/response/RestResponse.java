package com.iflytek.itsc.auth.service.common.response;

import com.iflytek.itsc.auth.service.common.enums.ErrorCodeEnum;
import lombok.Data;

/**
 * 本地版本的RestResponse类，用于解决外部依赖缺失问题
 * 用于包装API响应数据
 */
@Data
public class RestResponse<T> {
    
    private Integer code;
    private String message;
    private T data;
    private boolean success;
    /** 业务错误码（字符串，如 USER_NOT_FOUND / TOKEN_EXCEED_TIME） */
    private String errorCode;
    /** 业务错误提示 */
    private String errorMessage;
    
    /**
     * 构建成功响应（带数据）
     */
    public static <T> RestResponse<T> buildSuccess(T data) {
        RestResponse<T> response = new RestResponse<>();
        response.setCode(0);
        response.setMessage("success");
        response.setData(data);
        response.setSuccess(true);
        return response;
    }
    
    /**
     * 构建成功响应（无数据）
     */
    public static RestResponse buildSuccess() {
        RestResponse response = new RestResponse<>();
        response.setCode(0);
        response.setMessage("success");
        response.setSuccess(true);
        return response;
    }
    
    /**
     * 构建错误响应
     *
     * 注意：ErrorCodeEnum 的 errorCode 是**字符串**（USER_NOT_FOUND / TOKEN_EXCEED_TIME ...），
     * 这里以前直接 Integer.valueOf(...) 会抛 NumberFormatException，
     * 异常被过滤器兜住后返回 500「服务器内部错误」，
     * 前端拿不到业务错误码，也就没法跳登录页。
     * 现在按字符串存 code，并额外给一个数值 code 供前端判断。
     */
    public static RestResponse buildError(ErrorCodeEnum errorCode) {
        RestResponse response = new RestResponse<>();
        response.setCode(400);
        response.setMessage(errorCode.getErrorMsg());
        // 门户的响应拦截器读的是 errorCode / errorMessage / success，
        // 没有这两个字段就跳不到登录页，只会停在页面上报错。
        response.setErrorCode(errorCode.getErrorCode());
        response.setErrorMessage(errorCode.getErrorMsg());
        response.setSuccess(false);
        return response;
    }
}