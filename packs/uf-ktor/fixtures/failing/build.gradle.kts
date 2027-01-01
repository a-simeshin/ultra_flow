plugins { kotlin("jvm") version "2.3.0" }

repositories { mavenCentral() }

dependencies { testImplementation("junit:junit:4.13.2") }

apply(from = "ktor.gradle.kts")

java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}

kotlin.compilerOptions.jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17)
