import { Module } from "@nestjs/common";

@Module({
  providers: [{ provide: "role", useValue: "admin" }],
  exports: ["role"],
})
export class AccessModule {}
