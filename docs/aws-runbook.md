# AWS runbook

**Nothing here has been run on AWS.** No `apply`, no job, no query. Everything costs real money, so the owner decides first.

What was checked without AWS. The Terraform tests can be repeated with `terraform test`. The two package checks were made by hand on 23 December 2026 and their raw output was not kept:
- `terraform validate` and 7 mocked tests.
- The ARM64 job package was built. All its shared libraries are aarch64, but it was never started.
- The same build for x86_64 ran `simulate.py --engine single` here and gave the same numbers as the project's own Python. PySpark 3.5.2 (what EMR 7.5 ships) with local Python 3.12 gave the same numbers too.
- The dbt SQL was rendered for Athena and parsed. It was not run there.

## The benchmark

The same simulation, 2,000 portfolios x 20,000 years at 0.10 inch, two ways:

| | A: EMR Serverless | B: one machine |
|---|---|---|
| Hardware | driver + 8 workers, 4 vCPU and 8 GB each, ARM | one `c7g.large` (ARM, 2 vCPU, 4 GB), one core used |
| Command | `spark/simulate.py --engine spark` | `spark/simulate.py --engine single` |
| Code and data | `env.tar.gz` + `job.tar.gz` | the same two files |

### Fair comparison
- Same archives, so the same code, data, library versions, CPU family and random seeds (they depend only on the portfolio number).
- Three runs each. Report all three times and the median.
- Report two times: **total** (start-up included; A from the first upload to the finished job, B from the first download to the result) and **simulation only** (`seconds` in the result). The difference is start-up.
- Results must match: `strategies` and `limits_against_storms` equal in all six runs.
- **Spark wins** if the results match and A's median total is shorter than B's. Also report speed-up (B / A, both kinds of time), speed-up per core (divide by 32) and cost per run. Faster but dearer is a likely and acceptable result: say both.
- B is one process on one core. A win means "faster than the plain Python loop", not "a cluster beats one big machine". That second claim would need Spark on a 32-vCPU machine, which is not set up.

### Expected time (estimates from this laptop, not AWS)
Measured here at 200 and 64 portfolios (`evidence/simulate-portfolios.txt`, `evidence/spark-vs-single.txt`): 4 to 7 core-seconds per portfolio on a shared, loaded i7-8750H. For 2,000 portfolios:
- B: 2.2 to 3.3 hours per run.
- A: 4 to 7 minutes of simulation on 32 cores, if a Graviton core is about as fast and scaling is good. Add a few minutes of start-up (a guess).

## Steps

You need an AWS account, credentials in your shell (never in this repo), the AWS CLI, Terraform 1.11+, `uv` and the project's `.venv`. The `simulate` step also needs the local lake and models.

**0. Quota.** New accounts allow 16 vCPUs at once in EMR Serverless; this job needs 36. In Service Quotas, ask for 40 ("Max concurrent vCPUs per account", us-east-1). Without it, use `EXECUTORS=3` and compare on 12 cores.

**1. State bucket, then the budget alarm, then the rest.**
```bash
terraform -chdir=infra/terraform/bootstrap init
terraform -chdir=infra/terraform/bootstrap apply
cd infra/terraform
printf 'bucket = "%s"\nkey = "raincheck/bench.tfstate"\nregion = "us-east-1"\nuse_lockfile = true\n' \
  "$(terraform -chdir=bootstrap output -raw state_bucket)" > backend.hcl
echo 'alert_email = "YOU@example.com"' > terraform.tfvars      # both files are in .gitignore
terraform init -backend-config=backend.hcl
terraform apply -target=aws_budgets_budget.main                # the alarm first
terraform plan -out=plan && terraform apply plan && rm plan    # read the plan
cd ../..
```
Keep `bootstrap/terraform.tfstate`: it is the only record of the state bucket.

The budget is 20 USD a month. It mails at 80% spent and when AWS forecasts more than 100%. It **does not stop anything**, and billing data arrives hours late. The real limits are the job time-out (60 minutes) and the capacity cap (40 vCPU, 80 GB).

**2. Package.** `scripts/spark-aws.sh package` (about 145 MB). Delete `data/tmp/aws` first if library versions changed.

**3. Run A, three times, one after another.**
```bash
scripts/spark-aws.sh spark/simulate.py --portfolios 2000 --years 20000
```
Each run writes `data/sim/aws/<job>.json`: the result, `wall_seconds`, and the vCPU and GB hours billed. In the EMR console check once that 8 executors really started. Fewer means the comparison is not the one above.

**4. Run B.**
```bash
terraform -chdir=infra/terraform apply -var enable_box=true -var box_instance_type=c7g.large
terraform -chdir=infra/terraform output -raw bucket
aws s3 ls s3://BUCKET/code/                                   # pick the folder of one run in step 3
aws ssm start-session --target "$(terraform -chdir=infra/terraform output -raw machine)"   # needs the Session Manager plugin
```
On the machine (about 7 to 10 hours; it keeps running if the session drops):
```bash
mkdir ~/bench && cd ~/bench
cat > run.sh <<'EOF'
set -e
for i in 1 2 3; do
  rm -rf env job; start=$(date +%s)
  aws s3 cp --recursive s3://BUCKET/code/STAMP/ .
  mkdir env job; tar -xzf env.tar.gz -C env; tar -xzf job.tar.gz -C job
  RAINCHECK_ROOT=./job PYTHONPATH=./job OPENBLAS_NUM_THREADS=1 ./env/bin/python3.12 simulate.py \
    --engine single --portfolios 2000 --years 20000 > single-$i.json
  echo "run $i total $(($(date +%s) - start)) s" >> times.txt
done
aws s3 cp --recursive . s3://BUCKET/logs/single/ --exclude '*' --include 'single-*.json' --include times.txt
EOF
nohup bash run.sh > run.log 2>&1 &
```
Then on your computer:
```bash
aws s3 cp --recursive s3://BUCKET/logs/single/ data/sim/aws/single/
terraform -chdir=infra/terraform apply        # enable_box is false again: the machine is removed
```

**5. Check the results match.**
```bash
python3 - data/sim/aws/*.json data/sim/aws/single/single-*.json <<'EOF'
import json, sys
def key(f):
    t = open(f).read(); r, _ = json.JSONDecoder().raw_decode(t[t.index("{"):])
    return json.dumps([r["strategies"], r["limits_against_storms"]], sort_keys=True)
files = [f for f in sys.argv[1:] if not f.endswith(".run.json")]
print(len(files), "files,", "all equal" if len({key(f) for f in files}) == 1 else "DIFFERENT")
EOF
```
It must say 6 files. Copy the results and times into `evidence/`.

**6. Optional: dbt on Athena.** Untested.
```bash
uv pip install -p .venv dbt-athena
scripts/spark-aws.sh upload-lake
B=$(terraform -chdir=infra/terraform output -raw bucket)
ATHENA_STAGING=s3://$B/athena/ ATHENA_DATA_DIR=s3://$B/marts/ scripts/dbt.sh build --target aws
```

## Teardown

Save the results first: this deletes every object and every old version in the bucket.
```bash
aws emr-serverless stop-application --application-id "$(terraform -chdir=infra/terraform output -raw spark_application)"
terraform -chdir=infra/terraform destroy                  # wait for the application to be STOPPED first
terraform -chdir=infra/terraform state list               # must print nothing
terraform -chdir=infra/terraform/bootstrap destroy        # the state bucket, last
```
Verify that nothing is left (each should come back empty; a `TERMINATED` application is fine):
```bash
aws s3api list-buckets --query "Buckets[?starts_with(Name,'raincheck')].Name"
aws emr-serverless list-applications --query "applications[?starts_with(name,'raincheck') && state!='TERMINATED']"
aws ec2 describe-instances --filters Name=tag:project,Values=raincheck-bench Name=instance-state-name,Values=pending,running,stopping,stopped --query "Reservations[].Instances[].InstanceId"
aws ec2 describe-volumes --filters Name=tag:project,Values=raincheck-bench --query "Volumes[].VolumeId"
aws glue get-databases --query "DatabaseList[?starts_with(Name,'raincheck')].Name"
aws athena list-work-groups --query "WorkGroups[?Name=='raincheck']"
aws iam list-roles --query "Roles[?starts_with(RoleName,'raincheck')].RoleName"
aws resourcegroupstaggingapi get-resources --region us-east-1 --tag-filters Key=project --query "ResourceTagMappingList[?contains(ResourceARN,'raincheck')]"
```
The tag search can list deleted things for a while. Look at the bill again two days later.

## Cost

us-east-1, on demand, looked up 23 December 2026. Totals are **estimates**, without tax or free tiers.

| Price | USD | Source (date of the price file) |
|---|---|---|
| EMR Serverless ARM vCPU hour | 0.042094 | [AWS price list, EMR](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/ElasticMapReduce/current/us-east-1/index.json) (10 Dec 2026) |
| EMR Serverless ARM GB hour | 0.004628 | same |
| EMR Serverless disk above 20 GB per worker, GB hour | 0.000111 | same (not used here) |
| S3 Standard, GB month | 0.023 | [AWS price list, S3](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonS3/current/us-east-1/index.json) (14 Dec 2026) |
| Athena, TB scanned | 5.00 | [AWS price list, Athena](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonAthena/current/us-east-1/index.json) (1 Dec 2026) |
| Public IPv4 address, hour | 0.005 | [AWS price list, VPC](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonVPC/current/us-east-1/index.json) (14 Dec 2026) |
| `c7g.large` hour | 0.0725 | [DoiT](https://www.doit.com/compute/spot/us-east-1/c7g.large), third party, read 23 Dec 2026 |
| `t4g.large` hour | 0.0672 | [Holori](https://calculator.holori.com/aws/ec2/t4g.large/us-east-1), third party, read 23 Dec 2026 |
| gp3 disk, GB month | 0.08 | [AWS EBS pricing](https://aws.amazon.com/ebs/pricing), from a search summary, 23 Dec 2026 |

**Per hour**
- A, all 36 vCPU and 72 GB busy: 36 x 0.042094 + 72 x 0.004628 = **1.85**. At the cap (40, 80): 2.05.
- B, machine + 40 GB disk + address: **0.08**.

**Per run**
- A: about **0.20 to 0.40** (6 to 12 billed minutes). At most 1.85, when the time-out stops it.
- B: 2.2 to 3.3 hours, about **0.18 to 0.27**.
- The whole benchmark, three of each plus a failed try or two: **under 5 USD**.

**If forgotten for a month (730 hours)**
| Left behind | USD a month |
|---|---|
| Default stack, no job running (EMR stops after 5 idle minutes; only a few GB in S3) | under 0.10 |
| The `c7g.large` machine | about 60 (53 machine, 3 disk, 4 address) |
| The `t4g.large` machine (the default type) | about 56 |
| One stuck job | at most about 2: it is killed after 60 minutes |
| Jobs resubmitted non-stop at the cap (something broken or stolen credentials using this application) | about 1,500 |
