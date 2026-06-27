# ==============================================
# 统一错误处理模块 - 提供用户友好的错误信息
# ==============================================

class ErrorCode:
    """错误代码定义"""
    # 系统级错误
    SUCCESS = 0
    UNKNOWN_ERROR = 1
    NETWORK_ERROR = 2
    API_ERROR = 3
    FILE_ERROR = 4
    VALIDATION_ERROR = 5
    
    # 文件处理错误
    FILE_NOT_FOUND = 101
    FILE_READ_ERROR = 102
    FILE_WRITE_ERROR = 103
    FILE_TYPE_ERROR = 104
    FILE_SIZE_ERROR = 105
    
    # AI服务错误
    API_TIMEOUT = 201
    API_AUTH_ERROR = 202
    API_RATE_LIMIT = 203
    API_QUOTA_EXCEEDED = 204
    API_INVALID_RESPONSE = 205
    
    # 业务逻辑错误
    NO_FILES_TO_PROCESS = 301
    NO_CASE_INFO = 302
    PROCESSING_ERROR = 303


class FriendlyError(Exception):
    """友好错误类 - 提供用户友好的错误信息"""
    
    def __init__(self, error_code, message, detail="", suggestion=""):
        super().__init__(message)
        self.error_code = error_code
        self.message = message
        self.detail = detail
        self.suggestion = suggestion
    
    def to_dict(self):
        return {
            "error_code": self.error_code,
            "message": self.message,
            "detail": self.detail,
            "suggestion": self.suggestion
        }


class ErrorHandler:
    """错误处理器 - 统一管理错误信息和提示"""
    
    # 错误信息映射表
    error_messages = {
        # 系统级错误
        ErrorCode.UNKNOWN_ERROR: {
            "message": "系统发生未知错误",
            "suggestion": "请重试操作，如问题持续存在请联系技术支持"
        },
        ErrorCode.NETWORK_ERROR: {
            "message": "网络连接失败",
            "suggestion": "请检查网络连接，确保能正常访问互联网"
        },
        ErrorCode.API_ERROR: {
            "message": "AI服务调用失败",
            "suggestion": "请检查网络连接和API配置，稍后重试"
        },
        ErrorCode.FILE_ERROR: {
            "message": "文件操作失败",
            "suggestion": "请检查文件权限和存储空间"
        },
        ErrorCode.VALIDATION_ERROR: {
            "message": "参数验证失败",
            "suggestion": "请检查输入参数是否正确"
        },
        
        # 文件处理错误
        ErrorCode.FILE_NOT_FOUND: {
            "message": "文件不存在",
            "suggestion": "请确认文件路径是否正确"
        },
        ErrorCode.FILE_READ_ERROR: {
            "message": "文件读取失败",
            "suggestion": "请检查文件是否被其他程序占用或已损坏"
        },
        ErrorCode.FILE_WRITE_ERROR: {
            "message": "文件写入失败",
            "suggestion": "请检查磁盘空间是否充足，权限是否足够"
        },
        ErrorCode.FILE_TYPE_ERROR: {
            "message": "不支持的文件类型",
            "suggestion": "仅支持图片格式（JPG/PNG/WebP/BMP）和PDF文件"
        },
        ErrorCode.FILE_SIZE_ERROR: {
            "message": "文件过大",
            "suggestion": "请处理较小的文件或分批处理"
        },
        
        # AI服务错误
        ErrorCode.API_TIMEOUT: {
            "message": "AI服务响应超时",
            "suggestion": "网络延迟较高，请稍后重试，或减少单次识别数量"
        },
        ErrorCode.API_AUTH_ERROR: {
            "message": "API认证失败",
            "suggestion": "请检查API密钥是否正确配置"
        },
        ErrorCode.API_RATE_LIMIT: {
            "message": "API调用频率超限",
            "suggestion": "请稍后再试，或联系服务商提升限额"
        },
        ErrorCode.API_QUOTA_EXCEEDED: {
            "message": "API配额已用完",
            "suggestion": "请联系服务商购买更多配额"
        },
        ErrorCode.API_INVALID_RESPONSE: {
            "message": "AI服务返回无效数据",
            "suggestion": "请重试操作，如问题持续请联系技术支持"
        },
        
        # 业务逻辑错误
        ErrorCode.NO_FILES_TO_PROCESS: {
            "message": "未找到可处理的文件",
            "suggestion": "请确认选择的文件夹中包含图片或PDF文件"
        },
        ErrorCode.NO_CASE_INFO: {
            "message": "未填写案情信息",
            "suggestion": "请先填写案情信息，以便生成法律文书"
        },
        ErrorCode.PROCESSING_ERROR: {
            "message": "处理过程中发生错误",
            "suggestion": "请查看日志获取详细信息，或联系技术支持"
        }
    }
    
    @classmethod
    def get_error_info(cls, error_code):
        """获取错误信息"""
        return cls.error_messages.get(error_code, {
            "message": "未知错误",
            "suggestion": "请联系技术支持"
        })
    
    @classmethod
    def create_friendly_error(cls, error_code, detail=""):
        """创建友好错误实例"""
        info = cls.get_error_info(error_code)
        return FriendlyError(
            error_code=error_code,
            message=info["message"],
            detail=detail,
            suggestion=info["suggestion"]
        )
    
    @classmethod
    def format_error_message(cls, error):
        """格式化错误信息为用户友好的文本"""
        if isinstance(error, FriendlyError):
            parts = [f"❌ {error.message}"]
            if error.detail:
                parts.append(f"详情：{error.detail}")
            if error.suggestion:
                parts.append(f"💡 建议：{error.suggestion}")
            return "\n".join(parts)
        else:
            # 非友好错误，包装后返回
            info = cls.get_error_info(ErrorCode.UNKNOWN_ERROR)
            return f"❌ {info['message']}\n详情：{str(error)}\n💡 {info['suggestion']}"
    
    @classmethod
    def handle_exception(cls, exc, log_callback=None):
        """统一异常处理"""
        friendly_msg = cls.format_error_message(exc)
        
        if log_callback:
            log_callback(friendly_msg, "red")
        
        return friendly_msg


# 快捷函数
def friendly_error(error_code, detail=""):
    """创建友好错误的快捷函数"""
    return ErrorHandler.create_friendly_error(error_code, detail)


def handle_error(exc, log_callback=None):
    """处理错误的快捷函数"""
    return ErrorHandler.handle_exception(exc, log_callback)