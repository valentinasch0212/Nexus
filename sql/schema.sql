CREATE DATABASE IF NOT EXISTS `Lab_03`
   CHARACTER SET utf8mb4
   COLLATE utf8mb4_unicode_ci;
 USE `Lab_03`;

CREATE TABLE IF NOT EXISTS usuario (
  id_user      INT AUTO_INCREMENT PRIMARY KEY,
  nombre       VARCHAR(100)  NOT NULL,
  email        VARCHAR(150)  NOT NULL UNIQUE,
  contrasena   VARCHAR(255)  NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS tipo_post (
  id_tipo      INT AUTO_INCREMENT PRIMARY KEY,
  nombre_tipo  VARCHAR(100) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS post (
  id_post      INT AUTO_INCREMENT PRIMARY KEY,
  id_user      INT NOT NULL,
  id_tipo      INT NOT NULL,
  titulo       VARCHAR(150) NOT NULL,
  tema         VARCHAR(200) NOT NULL,
  contenido    TEXT NOT NULL,
  CONSTRAINT fk_post_user
    FOREIGN KEY (id_user) REFERENCES usuario(id_user)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_post_tipo
    FOREIGN KEY (id_tipo) REFERENCES tipo_post(id_tipo)
    ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;