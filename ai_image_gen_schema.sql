-- Production-ready SQL DDL and Seeding script for ai_image_gen database
-- Engineered for MySQL (InnoDB, utf8mb4 collation)

CREATE DATABASE IF NOT EXISTS `ai_image_gen` 
CHARACTER SET utf8mb4 
COLLATE utf8mb4_unicode_ci;

USE `ai_image_gen`;

-- Disable foreign key checks temporarily to support clean recreations
SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS `dealerships`;
DROP TABLE IF EXISTS `brands`;
DROP TABLE IF EXISTS `festivals`;
SET FOREIGN_KEY_CHECKS = 1;

-- -----------------------------------------------------
-- Table `brands`
-- -----------------------------------------------------
CREATE TABLE IF NOT EXISTS `brands` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `name` VARCHAR(100) NOT NULL,
  `code_prefix` VARCHAR(10) NOT NULL,
  `logo_url` VARCHAR(255) DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `idx_brand_prefix` (`code_prefix`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------
-- Table `dealerships`
-- -----------------------------------------------------
CREATE TABLE IF NOT EXISTS `dealerships` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `brand_id` INT NOT NULL,
  `name` VARCHAR(255) NOT NULL,
  `code` VARCHAR(50) NOT NULL,
  `contact_email` VARCHAR(255) DEFAULT NULL,
  `phone` VARCHAR(50) DEFAULT NULL,
  `address` TEXT DEFAULT NULL,
  `website` VARCHAR(255) DEFAULT NULL,
  `location` VARCHAR(100) DEFAULT NULL,
  `region` VARCHAR(50) NOT NULL,
  `powertrains` JSON NOT NULL,
  `active_models` JSON NOT NULL,
  `model_colors` JSON NOT NULL,
  `status` VARCHAR(50) NOT NULL DEFAULT 'active',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `idx_dealership_code` (`code`),
  CONSTRAINT `fk_dealerships_brands` 
    FOREIGN KEY (`brand_id`) 
    REFERENCES `brands` (`id`) 
    ON DELETE CASCADE 
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------
-- Table `festivals`
-- -----------------------------------------------------
CREATE TABLE IF NOT EXISTS `festivals` (
  `id` VARCHAR(100) NOT NULL,
  `name` VARCHAR(255) NOT NULL,
  `month` VARCHAR(20) NOT NULL,
  `day` INT NOT NULL,
  `applicable_regions` JSON NOT NULL,
  `scale` VARCHAR(20) NOT NULL,
  `prompt_concepts` JSON NOT NULL,
  `status` VARCHAR(50) NOT NULL DEFAULT 'active',
  `event_category` VARCHAR(50) NOT NULL DEFAULT 'festival',
  `allow_commercial_offers` BOOLEAN NOT NULL DEFAULT TRUE,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- -----------------------------------------------------
-- SEED DATA LOADING
-- -----------------------------------------------------

-- 1. Insert Brands
INSERT INTO `brands` (`id`, `name`, `code_prefix`, `logo_url`) VALUES
(1, 'Tata', 'TATA', '/assets/logos/tata.png'),
(2, 'Toyota', 'TOY', '/assets/logos/toyota.png'),
(3, 'Ford', 'FORD', '/assets/logos/ford.png');

-- 2. Insert Dealerships
INSERT INTO `dealerships` 
  (`id`, `brand_id`, `name`, `code`, `contact_email`, `phone`, `address`, `website`, `location`, `region`, `powertrains`, `active_models`, `model_colors`, `status`) 
VALUES
(1, 1, 'Tata Concorde South', 'TATA-CON-S01', 'concorde.south@tata.com', '+91 80 5555 1234', '12 Richmond Road, Bangalore', 'www.tataconcordesouth.co.in', 'Bengaluru', 'South', 
 '["EV", "PV"]', 
 '["Nexon", "Curvv", "Altroz"]', 
  '{"Nexon": "red", "Curvv": "blue", "Altroz": "white"}', 
 'active'),

(2, 2, 'Toyota National Motors', 'TOY-NAT-W02', 'national.sales@toyota.com', '+91 22 5555 5678', 'Plot 45, MIDC Industrial Area, Andheri East, Mumbai', 'www.toyotanational.co.in', 'Mumbai', 'West', 
 '["PV", "EV"]', 
 '["Fortuner", "Innova", "Hyryder"]', 
  '{"Fortuner": "black", "Innova": "bronze", "Hyryder": "blue"}', 
 'active'),

(3, 3, 'Ford Pioneer Motors', 'FORD-PIO-N03', 'support@pioneerford.com', '+91 11 5555 9012', 'Sector 15, G.T. Road, Gurgaon', 'www.pioneerford.com', 'Delhi-NCR', 'North', 
 '["PV"]', 
 '["Endeavour", "Mustang"]', 
  '{"Endeavour": "silver", "Mustang": "red"}', 
 'active');

-- 3. Insert Festivals
INSERT INTO `festivals` (`id`, `name`, `month`, `day`, `applicable_regions`, `scale`, `prompt_concepts`, `status`, `event_category`, `allow_commercial_offers`) VALUES
('fathers-day', 'Father\'s Day', 'June', 21, '["Global"]', 'minor_2_pack', 
 '["A glossy {color_name} {brand_name} {model_name} parked inside a premium modern dealership showroom decorated for Father\'\'s Day showcasing Father and child silhouette with the vehicle during a serene sunset drive, premium lifestyle lighting, warm inviting lights, realistic reflections.", "A happy family celebrating Father\'\'s Day standing proudly next to their new {color_name} {brand_name} {model_name} in a beautiful driveway decorated with Father and child silhouette with the vehicle during a serene sunset drive, premium lifestyle lighting, warm festive atmosphere.", "Macro detail close-up shot of the pristine body lines and headlight of a {color_name} {brand_name} {model_name}, reflecting elements of Father and child silhouette with the vehicle during a serene sunset drive, premium lifestyle lighting in the high-gloss paint, shallow depth of field.", "Dynamic action shot of a {color_name} {brand_name} {model_name} driving on a scenic highway during Father\'\'s Day with Father and child silhouette with the vehicle during a serene sunset drive, premium lifestyle lighting mood lighting, motion blur.", "An abstract artistic advertising poster layout featuring a {color_name} {brand_name} {model_name} silhouette with elegant light streaks, floating petals, and elements of Father and child silhouette with the vehicle during a serene sunset drive, premium lifestyle lighting in a minimalist design."]',
 'active', 'observance_day', FALSE),
('diwali', 'Diwali', 'November', 9, '["National"]', 'major_5_pack', 
 '["A glossy {color_name} {brand_name} {model_name} parked inside a premium showroom decorated with traditional Diwali clay diyas, hanging lanterns, and colorful marigold flower garlands, warm golden interior lighting, realistic glass reflections.", "A happy family dressed in traditional festive clothing standing next to their brand new {color_name} {brand_name} {model_name} in the driveway of their home, illuminated with sparklers, string lights, and small oil lamps, warm night atmosphere.", "Macro detail shot of the elegant headlight and front grille of a pristine {color_name} {brand_name} {model_name}, with reflecting warm golden light from nearby Diwali clay diyas sparkling in the glossy paint, shallow depth of field.", "Action shot of a {color_name} {brand_name} {model_name} driving smoothly down a wide city street lit by festive Diwali light arches and colorful fireworks exploding in the night sky, high-speed motion blur.", "An abstract artistic advertising composition featuring a {color_name} {brand_name} {model_name} silhouette surrounded by elegant golden swirls of light, floating marigold flower petals, traditional rangoli patterns, and a clean studio floor."]',
 'active', 'festival', TRUE);
