import { Module } from "@nestjs/common";

@Module({
  providers: [{ provide: "role", useValue: "reader" }],
  exports: ["role"],
})
export class AccessModule {}
