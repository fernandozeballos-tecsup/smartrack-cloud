CREATE DATABASE IF NOT EXISTS smartrack_nms
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

USE smartrack_nms;

CREATE TABLE IF NOT EXISTS network_events (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,

    operation_id VARCHAR(36),

    fecha_hora DATETIME(3) NOT NULL,
    zona_horaria VARCHAR(50) DEFAULT 'America/Lima',

    usuario VARCHAR(100),
    dispositivo VARCHAR(100) NOT NULL,
    ip_dispositivo VARCHAR(45),

    accion VARCHAR(100) NOT NULL,
    objetivo VARCHAR(150),

    valor_anterior JSON,
    valor_nuevo JSON,

    estado VARCHAR(30) NOT NULL,
    metodo_http VARCHAR(10),
    codigo_http INT,

    detalles JSON,

    INDEX idx_fecha (fecha_hora),
    INDEX idx_dispositivo (dispositivo),
    INDEX idx_accion (accion),
    INDEX idx_operation (operation_id)
);
